"""Register the Panda pad sites independently of the selected dynamics.
Only prepare_mounted selects the contact profile. The markers are passive.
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
        if root.find(".//site[@name='"+FACES[i]+"']") is not None:
            raise ValueError('Duplicate instrument site')
        ET.SubElement(tip,'site',name=FACES[i],pos=' '.join(f'{n:.12g}' for n in face),
                      xyaxes=f'-1 0 0 0 0 {sign}',type='sphere',size='.0001',group='5',rgba='0 0 0 0')
    return ET.tostring(root,encoding='unicode')


def prepare_mounted(xml, geometry):
    """The exact same compiler for layouts, recorded initial states and lab assets."""
    if geometry == 'stock':
        return instrument(xml), None
    if geometry not in ('fitted','compliant'):
        raise ValueError('Unknown Panda contact profile')
    import mujoco as mj
    from .fitted_geometry import fitted, assert_unchanged
    before = mj.MjModel.from_xml_string(xml)
    source, _ = fitted(xml)
    source = instrument(source)
    if geometry == 'fitted':
        return source, lambda model: assert_unchanged(before, model)
    from .compliant_hand import prepare
    plan = prepare(source)
    assert_unchanged(before, plan.base)
    return plan.xml, plan.check


def attach_mounted(env, resolution=None, lab=False, *, geometry='stock'):
    """Only entered by an explicit open. Compile before resetting the host."""
    source, check = prepare_mounted(env.env.model.get_xml(), geometry)
    env.reset_from_xml_string(source)
    m = env.sim.model._model
    if check is not None:
        check(m)
    if lab:
        from .lab.camera import tune
        tune(m)
    return SimpleNamespace(m=m,d=env.sim.data._data)


class MountedObserver:
    """Tap every solved step before any other observer can change the state."""
    def __init__(self,env,grid,tap):
        self.sim=env.sim
        self.g=grid
        self.tap=tap
        self.tick=0
        self.zero=float(grid.d.time)
        self.original=self.sim.step
        self.tap(0,self.g,None)
        self.sim.step=self._step

    def _step(self,*args,**kwargs):
        result=self.original(*args,**kwargs)
        self.tick+=1
        if abs(float(self.g.d.time)-self.zero-self.tick*.002)>1e-7:
            raise RuntimeError('The solver advanced by a different number of steps')
        self.tap(self.tick,self.g,None)
        return result

    def close(self):
        self.sim.step=self.original


# Below this line only the archived v3 section diagnostics use these helpers.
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
