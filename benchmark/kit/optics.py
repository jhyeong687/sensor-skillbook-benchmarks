"""Read-only cameras. No MJCF edits or extra bodies, no state labels in pixels."""
import numpy as np
import mujoco as mj

GROUP = np.array([0, 1, 0, 0, 0, 0], dtype=np.uint8)
from .config import RIG,CAM,IR,pose
TOP,TOP_TARGET,FOVY=pose('overhead')
SIDE_POS,SIDE_TARGET,SIDE_V=pose('front')
HEAT_POS=np.array(IR['xyz'],float)
HEAT_FOV=tuple(IR['fov_xy'])
DEPTH_LIMITS=RIG['measure_depth']['range_m']

def orient(camera,pos,forward,up,fovy):
    f=forward/np.linalg.norm(forward)
    u=up-f*np.dot(f,up)
    u=u/np.linalg.norm(u)
    camera.pos[:]=pos
    camera.forward[:]=f
    camera.up[:]=u
    camera.frustum_center=0
    camera.frustum_width=0
    camera.frustum_top=camera.frustum_near*np.tan(np.deg2rad(fovy*.5))
    camera.frustum_bottom=-camera.frustum_top

class Views:
    def __init__(self,m,d,width=384,height=288):
        self.m,self.d=m,d
        self.ren=mj.Renderer(m,height=height,width=width)
        self.opt=mj.MjvOption()
        self.opt.geomgroup[:]=GROUP
        self.opt.sitegroup[:]=0
    def close(self):self.ren.close()
    def read(self,skill):
        depth=skill=="measure_depth"
        cam="robot0_eye_in_hand" if skill in ("look_wrist","measure_depth") else "agentview"
        if depth:self.ren.enable_depth_rendering()
        else:self.ren.disable_depth_rendering()
        self.ren.update_scene(self.d, camera=cam,scene_option=self.opt)
        if skill=="look_left":
            for c in self.ren.scene.camera:
                orient(c,TOP,TOP_TARGET-TOP,np.array(CAM['overhead']['up'],float),FOVY)
        elif skill=="look_right":
            for c in self.ren.scene.camera:
                orient(c,SIDE_POS,SIDE_TARGET-SIDE_POS,np.array(CAM['front']['up'],float),SIDE_V)
        elif skill not in ('agentview','look_wrist','measure_depth'): raise KeyError(skill)
        image=self.ren.render().copy()
        if depth:
            # Metric optical-axis distance, uint16 in millimetres; zero is invalid.
            ok=np.isfinite(image)&(image>=DEPTH_LIMITS[0])&(image<=DEPTH_LIMITS[1])
            image=np.rint(np.where(ok,image*1000.,0.)).astype('<u2')
        return image

def heat_pixel(xy, z=.953):
    h=(HEAT_POS[2]-z)*np.tan(np.deg2rad(np.array(HEAT_FOV)*.5))
    return np.array([16.,12.])*(1.+(np.asarray(xy)[...,::-1]-HEAT_POS[:2][::-1])/h)-.5

class Thermal:
    """First-hit rays to visible geoms, gray-body radiance mixed within each pixel.
    Surface temperatures are scenario assumptions, not native LIBERO fields.
    """
    def __init__(self,m,d,seed=1,sub=3,pos=None,white=None,offset=None):
        self.m,self.d,self.sub=m,d,int(sub)
        self.pos=HEAT_POS.copy() if pos is None else np.asarray(pos,dtype=float)
        self.roomK=273.15+IR['room_C']
        self.sigma=IR['noise_white_K'] if white is None else float(white)
        offset=IR['noise_offset_K'] if offset is None else float(offset)
        self.rng=np.random.default_rng(seed)
        self.offset=self.rng.normal(0.,offset,(24,32))
        self.ck=np.indices((24,32)).sum(axis=0)%2
        self.frame=np.zeros((24,32),dtype=np.float32)
        y,x=np.indices((24*sub,32*sub))
        tx,ty=np.tan(np.deg2rad(np.array(HEAT_FOV)/2))
        dirs=np.stack([ty*(2*(y+.5)/len(y)-1),tx*(2*(x+.5)/x.shape[1]-1),-np.ones_like(x)],-1).reshape(-1,3)
        self.dirs=np.ascontiguousarray((dirs/np.linalg.norm(dirs,axis=1,keepdims=True)).ravel())
        self.ids=np.empty(len(dirs),dtype=np.int32)
        self.dist=np.empty(len(dirs),dtype=np.float64)
        self.body_names=[m.body(int(b)).name for b in m.geom_bodyid]
        self.L=np.full(m.ngeom+1,self.roomK**4)
        self.set_surfaces({})
    def set_surfaces(self,values):
        for i,name in enumerate(self.body_names):
            temp,eps=values.get(name, (26.,.85) if name.startswith(('gripper','robot')) else (22.,.92))
            self.L[i]=eps*(temp+273.15)**4+(1-eps)*self.roomK**4
    def trace(self):
        mj.mj_multiRay(self.m,self.d,self.pos,self.dirs,GROUP,True,-1,self.ids,self.dist,len(self.ids),3.5)
        return self.ids.copy()
    def apparent(self,ids):
        return self.L[ids].reshape(24,self.sub,32,self.sub).mean(axis=(1,3))**.25-273.15
    def capture(self,parity=None):
        ideal=self.apparent(self.trace())
        read=np.round(ideal+self.offset+self.rng.normal(0.,self.sigma,ideal.shape),1)
        if parity is None:self.frame[:]=read
        else:self.frame[self.ck==parity]=read[self.ck==parity]
        return self.frame.copy()
