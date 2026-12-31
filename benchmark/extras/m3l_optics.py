"""Read-only secondary cameras for M3L. Rendered without changing MJCF or the native camera."""
import numpy as np, mujoco as mj, json
from pathlib import Path
from kit.optics import orient
PLAN=json.loads(Path(__file__).with_name('m3l_plan.json').read_text())
SHOW=np.array([1,0,1,0,0,0],dtype=np.uint8)
class Auxiliary:
    def __init__(self,b):
        self.b=b;self.m=b.sim;self.d=b.mj_data
        self.r=mj.Renderer(self.m,height=128,width=128)
        self.opt=mj.MjvOption();self.opt.geomgroup[:]=SHOW
        self.base=self.m.body('base_mount').id
    def mount(self,slot,name):
        c=PLAN[slot][name]
        if isinstance(c,int):return self.d.cam_xpos[c].copy(),None,None,None,c
        pos,aim,deg=c
        p=np.array(pos);a=np.array(aim);u=np.array([0.,0.,1.])
        if slot=='wrist':
            R=self.d.xmat[self.base].reshape(3,3);o=self.d.xpos[self.base]
            p=R@p+o;a=R@a+o;u=R@np.array([0.,0.,-1.])
        return p,a,u,deg,0
    def read(self,slot,name,kind='rgb'):
        p,a,u,deg,cam=self.mount(slot,name)
        if kind=='depth':self.r.enable_depth_rendering()
        if kind=='mask':self.r.enable_segmentation_rendering()
        try:
            self.r.update_scene(self.d,camera=cam,scene_option=self.opt)
            if a is not None:
                for c in self.r.scene.camera:orient(c,p,a-p,u,deg)
            out=self.r.render().copy()
        finally:
            if kind=='mask':self.r.disable_segmentation_rendering()
            if kind=='depth':self.r.disable_depth_rendering()
        if kind!='depth':return out
        lo,hi=PLAN['readout']['range_mm']
        in_range=np.isfinite(out)&(out>=lo/1e3)&(out<=hi/1e3)
        return np.where(in_range,np.rint(1e3*out),0).astype('<u2')
    def close(self):self.r.close()

