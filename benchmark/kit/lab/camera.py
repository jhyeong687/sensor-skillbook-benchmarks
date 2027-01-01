"""Simulated sensor views and separate presentation cameras."""
import numpy as np
from ..optics import Views,orient
from ..config import pose
SHOTS={
    'look_right':pose('right'),
    'shoulder_left':pose('left'),
    'overview':((.237,-.914,1.371),(.01,.022,1.053),29.),
    'hero':((-.185,-.956,1.388),(.003,.025,1.021),30.),
    'rack':((.269,-.294,1.279),(-.04,.179,.966),28.),
    'glass':((-.302,-.475,1.143),(-.004,.036,1.023),23.),
    'cell':((.13,-.405,1.12),(-.036,.01,.977),22.5),
    'button':((-.082,-.399,1.114),(-.025,-.103,.969),38.),
    'side':((.52,.067,1.32),(-.031,.023,1.036),37.),
    'dose':((-.25,-.55,1.267),(.038,-.008,1.035),32.)
}
class LabViews(Views):
    depth_profile = 'lab'
    def read(self,name):
        if name not in SHOTS:return super().read(name)
        pos,target,f=SHOTS[name]
        return self.shot(pos,target,f)
    def shot(self,pos,target,fovy):
        self.ren.disable_depth_rendering()
        self.ren.update_scene(self.d,camera='agentview',scene_option=self.opt)
        for c in self.ren.scene.camera:
            orient(c,np.asarray(pos),np.array(target)-pos,np.array([0.,0.,1.]),fovy)
        return self.ren.render().copy()
class ShoulderViews(LabViews):
    def read(self,name):
        return super().read('shoulder_left' if name=='look_left' else name)

def tune(m,w=640,h=480):
    m.vis.global_.offwidth=max(w,m.vis.global_.offwidth)
    m.vis.global_.offheight=max(h,m.vis.global_.offheight)
    m.vis.quality.shadowsize=4096
    m.vis.quality.offsamples=4
    m.vis.headlight.ambient[:]=[.36,.37,.38]
    m.vis.headlight.diffuse[:]=[.23,.23,.24]
    m.vis.headlight.specular[:]=[.09,.09,.09]
    m.vis.map.shadowscale=.50
