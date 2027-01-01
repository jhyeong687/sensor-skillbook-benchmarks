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

def metric_to_mm(z, near_mm, far_mm):
    """Mask metric camera Z before rounding. A missing return stays zero."""
    if not 0 < near_mm < far_mm <= 65535:
        raise ValueError('Invalid depth range')
    ok = np.isfinite(z) & (z >= near_mm / 1000.) & (z <= far_mm / 1000.)
    return np.rint(np.where(ok, z, 0.) * 1000.).astype('<u2')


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
    depth_profile = 'Heat'

    def __init__(self,m,d,width=384,height=288,*,near_mm=None):
        lo,self.far_mm=RIG['benchmark_profiles'][self.depth_profile]['depth_mm']
        # The old limit is available only for explicit archive reconstruction.
        if near_mm is not None and near_mm not in (lo,195):
            raise ValueError('Unknown depth setting')
        self.near_mm=lo if near_mm is None else near_mm
        self.m,self.d=m,d
        self._surface = None
        self._size = width, height
        self.ren=mj.Renderer(m,height=height,width=width)
        self.opt=mj.MjvOption()
        self.opt.geomgroup[:]=GROUP
        self.opt.sitegroup[:]=0
    def close(self):self.ren.close()
    def surface(self):
        if self._surface is None:
            from .pixel_surface import SurfaceCamera
            camera = self.m.cam('robot0_eye_in_hand').id
            self._surface = SurfaceCamera(self.m, camera, *self._size, GROUP)
        return self._surface

    def metric(self):
        if self.depth_profile in ('Heat', 'lab') and self.near_mm != 195:
            return self.surface().capture(self.d)
        # Stock LIBERO and explicit reconstruction of legacy 195 mm recordings.
        self.ren.enable_depth_rendering()
        try:
            self.ren.update_scene(self.d,camera='robot0_eye_in_hand',scene_option=self.opt)
            return self.ren.render().copy()
        finally:
            self.ren.disable_depth_rendering()

    def read(self,skill):
        if skill=='measure_depth':
            return metric_to_mm(self.metric(),self.near_mm,self.far_mm)
        cam="robot0_eye_in_hand" if skill=="look_wrist" else "agentview"
        self.ren.disable_depth_rendering()
        self.ren.update_scene(self.d, camera=cam,scene_option=self.opt)
        if skill=="look_left":
            for c in self.ren.scene.camera:
                orient(c,TOP,TOP_TARGET-TOP,np.array(CAM['overhead']['up'],float),FOVY)
        elif skill=="look_right":
            for c in self.ren.scene.camera:
                orient(c,SIDE_POS,SIDE_TARGET-SIDE_POS,np.array(CAM['front']['up'],float),SIDE_V)
        elif skill not in ('agentview','look_wrist'): raise KeyError(skill)
        return self.ren.render().copy()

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
