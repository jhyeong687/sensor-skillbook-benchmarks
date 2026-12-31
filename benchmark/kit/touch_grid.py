"""Optional Google DeepMind MuJoCo touch_grid observer in new simulation copies.

Run before reset. Does not edit the original XML or any upstream file. Two
noncolliding, unrendered sites encode the local optical axes of the sensors.
"""
import xml.etree.ElementTree as ET
import numpy as np
import mujoco as mj
PLUGIN='skillbook.sensor.touch_grid'
LEGACY='mujoco.sensor.touch_grid'
SIDES=('left','right')
def specification(env,resolution=16,fov=12.5,*,compare=False,source_xml=None):
    # Spherical bins subtend +/-12.5 degrees. The focus is 40 mm behind the
    # flat pad face, so their footprint extends to +/-8.87 mm at its centre.
    if resolution not in (8,16,32):raise ValueError('Use 8, 16, or 32 cells per side')
    text=env.env.model.get_xml() if source_xml is None else source_xml
    r=ET.fromstring(text)
    ext=r.find('extension')
    if ext is None:ext=ET.SubElement(r,'extension')
    if ext.find(f'plugin[@plugin="{PLUGIN}"]') is None:ET.SubElement(ext,'plugin',plugin=PLUGIN)
    if compare:ET.SubElement(ext,'plugin',plugin=LEGACY)
    sensors=r.find('sensor')
    if sensors is None:sensors=ET.SubElement(r,'sensor')
    for i,(side,sgn) in enumerate(zip(SIDES,(1,-1))):
        body=r.find(f'.//body[@name="gripper0_finger_joint{i+1}_tip"]')
        pad=body.find(f'geom[@name="gripper0_finger{i+1}_pad_collision"]')
        assert pad.get('type')=='box' and np.allclose(np.fromstring(pad.get('size'),sep=' '),[.008,.004,.008])
        centre=np.fromstring(pad.get('pos'),sep=' ')
        name='skillbook_touch_'+side
        center=centre+[0,sgn*.036,0]
        ET.SubElement(body,'site',name=name,pos=' '.join(map(str,center)),size='.0001',rgba='0 0 0 0',
                      group='5',xyaxes=f'-1 0 0 0 0 {sgn}')
        element=ET.SubElement(sensors,'plugin',name=name,plugin=PLUGIN,objtype='site',objname=name)
        for k,v in [('size',f'{resolution} {resolution}'),('fov',f'{fov} {fov}'),('gamma','0'),('nchannel','3')]:
            ET.SubElement(element,'config',key=k,value=v)
        if compare:
            raw=ET.fromstring(ET.tostring(element))
            raw.set('plugin',LEGACY);raw.set('name',name+'_legacy');sensors.append(raw)
    return ET.tostring(r,encoding='unicode')
def attach(env,resolution=16,fov=12.5,lab=False,compare=False):
    from .grid_build import load
    load()
    env.reset_from_xml_string(specification(env,resolution,fov,compare=compare))
    if lab:
        from .lab.camera import tune
        tune(env.sim.model._model)
    return NativeGrid(env.sim.model._model,env.sim.data._data,resolution)
class NativeGrid:
    def __init__(self,m,d,resolution=16):
        self.m,self.d,self.n=m,d,resolution
        self.sensors=[d.sensor('skillbook_touch_'+s) for s in SIDES]
        self.sites=[d.site('skillbook_touch_'+s) for s in SIDES]
        assert all(z.data.size==resolution**2*3 for z in self.sensors)
    def raw(self):
        return np.stack([s.data.reshape(3,self.n,self.n) for s in self.sensors])
    def legacy(self):
        return np.stack([self.d.sensor('skillbook_touch_'+k+'_legacy').data.reshape(3,self.n,self.n) for k in SIDES])[:,[1,2,0]].transpose(0,2,3,1)
    def read(self):
        # Preserve signs. touch_grid native storage is z, x, y in site coordinates.
        return self.raw()[:,[1,2,0]].transpose(0,2,3,1)

class Observer:
    """Attach after reset, before the ordinary Rig. Detach in reverse order."""
    def __init__(self,env,grid,tap=None):
        from .tactile import Buffer
        self.g=grid;self.tick=0;self.sim=env.sim;self.original=self.sim.step;self.tap=tap
        self.window=Buffer('Skillbook touch_grid, welded-body signs',grid.n,100,'side[L,R],component[N,U,V],H,W')
        self.read()
        self.sim.step=self._step
    def read(self):
        raw=self.g.raw()
        val=raw[:,[1,2,0]].transpose(0,2,3,1)
        self.window.append(self.tick*.002,val,raw)
        if self.tap:self.tap(self.tick,self.g,val)
    def _step(self,*a,**kw):
        x=self.original(*a,**kw);self.tick+=1
        if not self.tick%5:self.read()
        return x
    def close(self):self.sim.step=self.original
    def __enter__(self):return self
    def __exit__(self,*a):self.close()
