"""One optional external camera pose and wrist depth mask. No extra optical centres in the scene."""
from .compatibility import StockViews
from .optics import orient
from .mount_inputs import DESIGN
import numpy as np
class MountedViews(StockViews):
    @classmethod
    def for_profile(cls, model, data, profile, **kw):
        """Use a single native raster for all four LIBERO camera products."""
        size = profile['resolution']
        return cls(model, data, width=size, height=size, **kw)

    def __init__(self,*args,view='front',**kw):
        if view not in DESIGN['candidates']:raise ValueError('Unknown camera mode')
        self.selected=view
        super().__init__(*args,**kw)
    def pose(self,name):
        p,t,angle=DESIGN['candidates'][name]
        up=np.array([-1.,0.,0.]) if name.startswith('overhead') else np.array([0.,0.,1.])
        for c in self.ren.scene.camera:orient(c,np.array(p),np.subtract(t,p),up,angle)
    def read(self,skill):
        if skill=='look_right' and self.selected!='front':
            self.ren.disable_depth_rendering()
            self.ren.update_scene(self.d,camera='agentview',scene_option=self.opt)
            self.pose(self.selected)
            return self.ren.render().copy()
        return super().read(skill)
