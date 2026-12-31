"""Registered in this Python process only, after LIBERO configuration."""
from . import HERE
from robosuite.models.objects import MujocoXMLObject
from libero.libero.envs.base_object import register_object

class Instrument(MujocoXMLObject):
    def __init__(self,name,joints=None):
        super().__init__(str(HERE/(self.category+'.xml')),name=name,joints=joints,
                         obj_type="all",duplicate_collision_geoms=False)
        self.category_name=self.category
        self.rotation=(0.,0.)
        self.rotation_axis="z"
        self.object_properties={"vis_site_names":{}}

@register_object
class SampleCell(Instrument):
    category='sample_cell'
    def __init__(self,name):
        super().__init__(name,joints=[dict(type='free',damping='0.0005')])

@register_object
class MeterDock(Instrument):
    category='meter_dock'
