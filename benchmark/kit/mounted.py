"""One optional external camera pose and wrist depth mask. No extra optical centres in the scene."""
from .compatibility import StockViews
from .optics import orient
from .mount_inputs import DESIGN
import numpy as np
class MountedViews(StockViews):
    def __init__(self,*args,view='front',near_mm=195,**kw):
        if view not in DESIGN['candidates'] or near_mm not in (70,195):raise ValueError('Unknown camera mode')
        self.selected=view;self.near_mm=near_mm
        super().__init__(*args,**kw)
    def pose(self,name):
        p,t,angle=DESIGN['candidates'][name]
        up=np.array([-1.,0.,0.]) if name.startswith('overhead') else np.array([0.,0.,1.])
        for c in self.ren.scene.camera:orient(c,np.array(p),np.subtract(t,p),up,angle)
    def metric(self):
        self.ren.enable_depth_rendering()
        try:
            self.ren.update_scene(self.d,camera='robot0_eye_in_hand',scene_option=self.opt)
            return self.ren.render().copy()
        finally:self.ren.disable_depth_rendering()
    def read(self,skill):
        if skill=='look_right' and self.selected!='front':
            self.ren.disable_depth_rendering()
            self.ren.update_scene(self.d,camera='agentview',scene_option=self.opt)
            self.pose(self.selected)
            return self.ren.render().copy()
        if skill=='measure_depth' and self.near_mm!=195:
            image=self.metric()
            ok=np.isfinite(image)&(image>=self.near_mm*.001)&(image<=2.)
            return np.rint(np.where(ok,image*1000.,0.)).astype('<u2')
        return super().read(skill)
