"""Finite compliance in the Panda *contact solve*, never in the observation.

Given a compiled, instrumented fitted model, produce a standalone MJCF using
ordinary MuJoCo 3.3 contact pairs. No callbacks, mjData edits or extra DOFs.
See CONTACT.ko.md for the constitutive law, assumptions and limits.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import math
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np

PAD = ('gripper0_finger1_pad_collision', 'gripper0_finger2_pad_collision')
SHELL = ('gripper0_finger1_collision', 'gripper0_finger2_collision')
VISUAL = ('gripper0_finger1_visual', 'gripper0_finger2_visual')
SKIN = ('padfit_skin_1', 'padfit_skin_2')
CENTRE = np.array([[0., -.005, -.015], [0., .005, -.015]])
HALF = np.array([.008, .004, .008])
RADIUS = .0005
MESH = 'ss_pad_fillet'
STEP = .002
RATIO = 20.
TRAVEL = .001
REFERENCE_N = 20.       # single-finger actuator rating in the upstream XML
TIP_KG = .010           # terminal rigid body, not the reflected arm inertia
K = REFERENCE_N / TRAVEL
B = 2 * math.sqrt(K * TIP_KG)
C = B + STEP*K
S = STEP*C
MU = 1.                 # sliding coefficient of the original finger shell
TORSION = .005          # metres, same shell, no inherited object torsion
FRICTION = (MU, MU, TORSION, .0001, .0001)
DIM = 4
MATERIAL = 'panda-compliant-v1'


def _text(v):
    return ' '.join(format(float(x), '.16g') for x in np.ravel(v))


def _same(a, b, label, *, atol=1e-9):
    if not np.allclose(a, b, rtol=1e-10, atol=atol):
        raise ValueError('Contact model mismatch: '+label)


def _rotation(q):
    mat = np.empty(9)
    mj.mju_quat2Mat(mat, q)
    return mat.reshape(3, 3)


def vertices(m, geom_id):
    """Compiled mesh vertices in the geom's parent body frame."""
    mid = int(m.geom_dataid[geom_id])
    if m.geom_type[geom_id] != mj.mjtGeom.mjGEOM_MESH or mid < 0:
        raise ValueError('Expected a mesh on a finger')
    first = m.mesh_vertadr[mid]
    cloud = m.mesh_vert[first:first+m.mesh_vertnum[mid]]
    return cloud @ _rotation(m.geom_quat[geom_id]).T + m.geom_pos[geom_id]


@lru_cache(maxsize=1)
def fillet():
    """One convex rounded box. No tiling and no overlapping edge spheres."""
    level = 6
    directions = np.array([(i,j,level-i-j) for i in range(level+1)
                            for j in range(level+1-i)], float)
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    points = np.vstack([np.asarray(signs)*(HALF-RADIUS+RADIUS*directions)
                        for signs in product((-1., 1.), repeat=3)])
    points.setflags(write=False)
    return points


def validate_tip(m, side):
    """The visual and physical rounded pad share one mesh and an exact face site."""
    pad = m.geom(PAD[side])
    skin = m.geom(SKIN[side])
    if pad.dataid[0] != m.mesh(MESH).id or skin.dataid[0] != pad.dataid[0]:
        raise ValueError('The visible and physical pads must share the pad mesh')
    if pad.bodyid[0] != skin.bodyid[0] or skin.contype[0] or skin.conaffinity[0]:
        raise ValueError('The skin is visual only')
    _same(pad.pos, skin.pos, 'visible pad centre')
    _same(pad.quat, skin.quat, 'visible pad rotation')
    actual = vertices(m, pad.id) - CENTRE[side]
    expected = fillet()
    if actual.shape != expected.shape:
        raise ValueError('Unexpected pad vertex count')
    # Mesh compilation recentres vertices and may permute their order.
    diff = np.max(np.abs(actual[:,None,:]-expected[None,:,:]), axis=2)
    if not np.isfinite(diff).all() or max(diff.min(0).max(),diff.min(1).max()) > 1e-7:
        raise ValueError('Pad fillet, orientation or mount is different')
    sign = 1-2*side
    return CENTRE[side] - [0.,sign*HALF[1],0.]


def clearance(m, side, name):
    """Lower bound on recess throughout the closed pad footprint."""
    s = 1-2*side
    shell = m.geom(name)
    pad_body = m.geom(PAD[side]).bodyid[0]
    if m.body_parentid[pad_body] != shell.bodyid[0]:
        raise ValueError('The finger and pad must be on the same rigid link')
    _same(m.body_quat[pad_body], [1,0,0,0], 'tip body axes')
    face = s*(m.body_pos[pad_body,1]+CENTRE[side,1])-HALF[1]
    y = s*vertices(m, shell.id)[:,1]
    return float(y.min()-face), float(y.max()), float(face)


def _recess(root, base, names):
    # Retract just the housing. Original back surface, fingertip centre, jaw
    # limits, mass and inertia stay fixed. Handle both mirrored fingers.
    m = base
    ids = [m.geom(n).id for n in names]
    asset = m.geom_dataid[ids[0]]
    if set(np.flatnonzero((m.geom_type==mj.mjtGeom.mjGEOM_MESH) &
                          (m.geom_dataid==asset))) != set(ids):
        raise ValueError('Expected a mesh shared only by the two fingers')
    mesh = root.find("./asset/mesh[@name='"+m.mesh(asset).name+"']")
    _same(np.fromstring(mesh.get('scale','1 1 1'),sep=' '), [1,1,1], 'housing mesh scale')
    gap, back, face = clearance(m, 0, names[0])
    front = gap+face
    if not (0 < gap < TRAVEL and back > face+TRAVEL):
        raise ValueError('Unrecognized finger shell depth')
    scale = (back-face-TRAVEL)/(back-front)
    offset = back*(1-scale)
    mesh.set('scale',_text([1.,scale,1.]))
    for side,name in enumerate(names):
        node = root.find(".//worldbody//geom[@name='"+name+"']")
        _same(np.fromstring(node.get('pos','0 0 0'),sep=' '), [0,0,0], 'finger position')
        _same(np.fromstring(node.get('quat','1 0 0 0'),sep=' '),
              [1,0,0,0] if side==0 else [0,0,0,1], 'finger mirror')
        _same(clearance(m,side,name), (gap,back,face), 'symmetric shell',atol=1e-7)
        node.set('pos',_text([0., (1-2*side)*offset, 0.]))


def _preflight(m):
    if (m.opt.cone != mj.mjtCone.mjCONE_ELLIPTIC or
            m.opt.integrator != mj.mjtIntegrator.mjINT_EULER or m.opt.noslip_iterations or
            m.opt.enableflags & int(mj.mjtEnableBit.mjENBL_OVERRIDE) or m.nflex or m.npair):
        raise ValueError('Unsupported contact override, integration, flex or predefined pairs')
    _same([m.opt.timestep,m.opt.impratio], [STEP,RATIO], 'step and friction impedance')
    for side,name in enumerate(PAD):
        g = m.geom(name)
        _same(g.size, HALF, 'source box')
        _same(g.pos, CENTRE[side], 'source centre')
        _same(g.quat, [0,0,0,1], 'source axes')
        _same(m.body_mass[g.bodyid[0]], TIP_KG, 'reference tip mass')
        a = m.actuator('gripper0_gripper_finger_joint'+str(side+1))
        _same(a.forcerange, [-REFERENCE_N,REFERENCE_N], 'nominal drive')
        _same(m.geom(SHELL[side]).friction[:2], [MU,TORSION], 'finger friction')
        if not a.forcelimited[0] or g.type[0]!=mj.mjtGeom.mjGEOM_BOX:
            raise ValueError('Expected a force-limited Panda with box pads')


def _eligible(m):
    """Match exactly the ordinary rigid broad-phase and masking rules.

    Explicit pairs bypass masks in MuJoCo. Do not re-enable a visual mesh,
    a replaced collision hull, a weld, a filtered parent or an exclusion.
    """
    fingers = {m.geom(n).id for n in PAD+SHELL}
    b = m.geom_bodyid
    w = m.body_weldid[b]
    parent = m.body_weldid[m.body_parentid[w]]
    skip = not (m.opt.disableflags & int(mj.mjtDisableBit.mjDSBL_FILTERPARENT))
    exclusions = set(map(int, m.exclude_signature))
    for i in sorted(fingers):
        mask = (m.geom_contype[i]&m.geom_conaffinity)|(m.geom_conaffinity[i]&m.geom_contype)
        valid = (mask!=0) & (w[i]!=w)
        if skip and w[i]:
            valid &= (w==0) | ((parent!=w[i]) & (w!=parent[i]))
        for j in np.flatnonzero(valid):
            j = int(j)
            if j in fingers and j < i:
                continue
            lo,hi = sorted((int(b[i]),int(b[j])))
            if ((lo << 16) | hi) in exclusions:
                continue
            yield min(i,j),max(i,j),1+int(j in fingers)


@lru_cache(maxsize=4096)
def coefficients(inv_weight, layers=1):
    """Return (d, solref, solreffriction) of a native elliptic contact pair.

    In the unconstrained quadratic region of the cone the exact normal row is
        f_n = -(K*g + C*v_n + S*a_n) / layers.
    The cone solve still couples friction, arm motion and every other contact.
    A second compliant surface in series doubles compliance.
    """
    if not math.isfinite(inv_weight) or inv_weight <= 0 or layers not in (1,2):
        raise ValueError('Invalid inverse weight or layer count')
    scale = inv_weight*S/layers
    d = scale/(1.+scale)
    if not .0001 < d < .9999:
        raise ValueError('Pair impedance would be clamped by MuJoCo')
    return d, (-K*d/S, -d/STEP), (0., -d/(STEP*math.sqrt(RATIO)))


def _weight(m, i, j):
    return float(m.body_invweight0[m.geom_bodyid[i],0]+m.body_invweight0[m.geom_bodyid[j],0])


def _nodes(root, base):
    """Name only previously unnamed geom partners. No original name changes."""
    nodes = {}
    world = root.find('worldbody')
    for body in [world,*world.iter('body')]:
        if body is world:
            idx = 0
        else:
            if not body.get('name'):
                continue
            idx = base.body(body.get('name')).id
        active = body.findall('geom')
        if base.body_geomnum[idx]!=len(active):
            raise ValueError('Unexpected compiled geom order')
        for offset,g in enumerate(active):
            i = int(base.body_geomadr[idx])+offset
            if base.geom(i).name != g.get('name',''):
                raise ValueError('Geom order changed during compilation')
            nodes[i] = g
    return nodes


@dataclass
class HandPlan:
    xml: str
    base: object

    def check(self, model):
        verify(self.base, model)


def prepare(xml):
    """Input is fitted, instrumented XML. Returns MJCF and a verification plan."""
    root = ET.fromstring(xml)
    base = mj.MjModel.from_xml_string(xml)
    _preflight(base)
    nodes = _nodes(root,base)
    _recess(root,base,SHELL)
    _recess(root,base,VISUAL)
    ET.SubElement(root.find('asset'),'mesh',name=MESH,vertex=_text(fillet()))
    for name in PAD+SKIN:
        g = nodes[base.geom(name).id]
        g.set('type','mesh')
        g.attrib.pop('size')
        g.set('mesh',MESH)
    contact = root.find('contact')
    if contact is None:
        contact = ET.SubElement(root,'contact')
    for i,j,layers in _eligible(base):
        first,second = nodes[i],nodes[j]
        for k,g in ((i,first),(j,second)):
            if not g.get('name'):
                g.set('name','ss_partner_'+str(k))
        d,ref,tref = coefficients(_weight(base,i,j),layers)
        # Use zero activation distance on the fingers only. The microwave's
        # inherited 1 mm positive margin can otherwise load an air gap.
        ET.SubElement(contact,'pair',geom1=first.get('name'),geom2=second.get('name'),
                      condim=str(DIM), friction=_text(FRICTION),
                      margin='0',gap='0',
                      solimp=_text([d,d,.001,.5,2]),solref=_text(ref),solreffriction=_text(tref))
    return HandPlan(ET.tostring(root,encoding='unicode'),base)


def verify(a, m):
    """Reject missing/extra contact pairs or altered dynamics before recording."""
    if (m.nq,m.nv,m.nu,m.ngeom,m.nbody,m.nsite)!=(a.nq,a.nv,a.nu,a.ngeom,a.nbody,a.nsite):
        raise ValueError('Model topology changed')
    for key in ('timestep','impratio','cone','integrator','solver','disableflags','enableflags',
                'iterations','noslip_iterations','gravity','density','viscosity'):
        _same(getattr(m.opt,key),getattr(a.opt,key),key)
    for key in ('body_mass','body_inertia','body_ipos','body_iquat','body_pos','body_quat',
                'body_invweight0','dof_armature','dof_damping','dof_frictionloss','jnt_range',
                'actuator_gainprm','actuator_biasprm','actuator_ctrlrange','actuator_forcerange',
                'qpos0','cam_pos','cam_quat','cam_fovy','site_pos','site_quat','geom_bodyid',
                'geom_contype','geom_conaffinity','geom_group','geom_rgba','geom_friction',
                'geom_condim','geom_solimp','geom_solref','geom_margin','geom_gap','exclude_signature'):
        _same(getattr(m,key),getattr(a,key),key)
    unchanged = [i for i in range(m.ngeom) if a.geom(i).name not in PAD+SHELL+SKIN+VISUAL]
    for key in ('geom_type','geom_size','geom_pos','geom_quat'):
        _same(getattr(m,key)[unchanged],getattr(a,key)[unchanged],key)
    for side in (0,1):
        validate_tip(m,side)
        for names in (SHELL,VISUAL):
            _,old_end,_ = clearance(a,side,names[side])
            free,new_end,_ = clearance(m,side,names[side])
            _same([free,new_end],[TRAVEL,old_end],'housing recess and outer face',atol=1e-7)
    pairs = list(_eligible(a))
    if not pairs or m.npair != len(pairs):
        raise ValueError('Incomplete or extra contact material pairs')
    rows = {tuple(sorted((int(i),int(j)))):k for k,(i,j) in enumerate(zip(m.pair_geom1,m.pair_geom2))}
    if len(rows)!=len(pairs) or any((i,j) not in rows for i,j,_ in pairs):
        raise ValueError('Changed pair eligibility or duplicate pair')
    order = [rows[i,j] for i,j,_ in pairs]
    params = [coefficients(_weight(m,i,j),l) for i,j,l in pairs]
    _same(m.pair_solimp[order],[[d,d,.001,.5,2] for d,_,_ in params],'pair impedance')
    _same(m.pair_solref[order],[r for _,r,_ in params],'normal law')
    _same(m.pair_solreffriction[order],[t for _,_,t in params],'shear law')
    _same(m.pair_dim[order],DIM,'pair dimension')
    _same(m.pair_friction[order],FRICTION,'pair friction')
    _same(m.pair_margin,0.,'finger activation margin')
    _same(m.pair_gap,0.,'finger gap')
