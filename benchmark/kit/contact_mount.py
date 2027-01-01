"""Ideal, contact-only Panda instrumentation on existing rigid parts.

No new inertial, collision, visual or actuator geometry. The four invisible
sites locate the two load sections and the two alternative flush pad faces.
The native FT site locates the wrist section. These are NOT uncorrected
parent-child reaction gauges, instrument electronics or calibrated gel.
"""
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import numpy as np

SIDES = ('left', 'right')
WRIST = 'gripper0_ft_frame'
ROOTS = tuple('ss_root_' + s for s in SIDES)
FACES = tuple('ss_face_' + s for s in SIDES)


def instrument(xml):
    root = ET.fromstring(xml)
    base = root.find(".//body[@name='gripper0_right_gripper']")
    if base is None or base.find("site[@name='" + WRIST + "']") is None:
        raise ValueError('Missing native wrist section')
    for i, side in enumerate(SIDES):
        sign = 1-2*i
        body = base.find(f"body[@name='gripper0_{side}finger']")
        if body is None:
            raise ValueError('Missing finger root')
        joint = body.find(f"joint[@name='gripper0_finger_joint{i+1}']")
        tip = body.find(f"body[@name='gripper0_finger_joint{i+1}_tip']")
        if joint is None or joint.get('type') != 'slide' or tip is None:
            raise ValueError('Expected a translating Panda finger with a rigid tip')
        pad = tip.find(f"geom[@name='gripper0_finger{i+1}_pad_collision']")
        if pad is None or pad.get('type') != 'box':
            raise ValueError('Pad collision box missing')
        half = np.fromstring(pad.get('size',''),sep=' ')
        if not np.allclose(half,[.008,.004,.008],rtol=0,atol=1.e-10):
            raise ValueError('Unexpected pad dimensions')
        face = np.fromstring(pad.get('pos'),sep=' ') - [0,sign*half[1],0]
        # U=-finger X, V=+/-finger Z, positive N=+/-finger Y, into the pad.
        for parent,name,pos in ((body,ROOTS[i],joint.get('pos','0 0 0')),
                                (tip,FACES[i],' '.join(f'{n:.12g}' for n in face))):
            if root.find(".//site[@name='"+name+"']") is not None:
                raise ValueError('Duplicate instrument site')
            ET.SubElement(parent,'site',name=name,pos=pos,xyaxes=f'-1 0 0 0 0 {sign}',
                          type='sphere',size='.0001',group='5',rgba='0 0 0 0')
    return ET.tostring(root,encoding='unicode')


def attach_mounted(env, resolution=None, lab=False, *, fitted_geometry=False):
    """Used only by the explicit open operation. No angular plugin is required."""
    source = env.env.model.get_xml()
    if fitted_geometry:
        import mujoco as mj
        from .fitted_geometry import fitted, assert_unchanged
        before = mj.MjModel.from_xml_string(source)
        source,_ = fitted(source)
    env.reset_from_xml_string(instrument(source))
    m = env.sim.model._model
    if lab:
        from .lab.camera import tune
        tune(m)
    if fitted_geometry:
        assert_unchanged(before,m)
    return SimpleNamespace(m=m,d=env.sim.data._data)


class MountedObserver:
    """Sample on the same simulation ticks as the original 100 Hz pad tap."""
    def __init__(self,env,grid,tap):
        self.sim=env.sim
        self.g=grid
        self.tap=tap
        self.tick=0
        self.original=self.sim.step
        self.tap(0,self.g,None)
        self.sim.step=self._step

    def _step(self,*args,**kwargs):
        result=self.original(*args,**kwargs)
        self.tick+=1
        if self.tick % 5 == 0:
            self.tap(self.tick,self.g,None)
        return result

    def close(self):
        self.sim.step=self.original


def mount_bases(data, pad_centres, reference):
    """Validate pose and pad registration without using object poses or labels."""
    frames=[np.asarray(data.site(name).xmat).reshape(3,3) for name in (*ROOTS,WRIST)]
    for k in (0,1):
        face=data.site(FACES[k])
        expected=pad_centres[k]-.004*reference[k][:,2]
        if np.max(np.abs(face.xpos-expected))>1.e-7 or np.max(np.abs(face.xmat.reshape(3,3)-frames[k]))>1.e-6:
            raise ValueError('Flush tactile face is displaced or rotated')
    if np.max(np.abs(np.array(frames)-np.array(reference)))>1.e-6:
        raise ValueError('Instrument axes disagree with physical gripper frames')
    return frames


def palm_residual(wrist_local, finger_local, frames):
    """Map both finger forces to the wrist basis *before* subtracting them."""
    world = frames[0]@finger_local[0]+frames[1]@finger_local[1]
    residual = np.asarray(wrist_local) - frames[2].T@world
    return residual
