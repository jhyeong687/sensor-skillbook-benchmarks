"""Reject stale collision recipes. Compare visible surfaces in body coordinates.

Names alone cannot catch geometry scaling, offsets or axis changes. Compare
support distances for 26 directions, with tolerance for mesh compiler rounding.
This is a registration guard, not a bound on interior concavities. Off-line
point-to-surface distances are evaluated separately.
"""
from functools import lru_cache
from itertools import product
from pathlib import Path
import hashlib
import json
import numpy as np

ROOT = Path(__file__).resolve().parent
DIRECTIONS = np.asarray([p for p in product((-1.,0.,1.),repeat=3) if any(p)])
DIRECTIONS /= np.linalg.norm(DIRECTIONS, axis=1)[:,None]


@lru_cache(maxsize=1)
def catalog():
    return json.loads((ROOT/'registration.json').read_text())


def support(kind, origin, rotation, radius, vertices=None):
    u = DIRECTIONS @ np.asarray(rotation)
    v = DIRECTIONS @ np.asarray(origin)
    if kind == 'mesh':
        h = (np.asarray(vertices) @ u.T).max(0)
    elif kind == 'box':
        h = np.abs(u) @ radius
    elif kind == 'cylinder':
        h = radius[0]*np.linalg.norm(u[:,:2],axis=1) + radius[1]*abs(u[:,2])
    elif kind == 'capsule':
        h = radius[0] + radius[1]*abs(u[:,2])
    elif kind == 'sphere':
        h = radius[0]
    else:
        raise ValueError('Unsupported registered surface ' + kind)
    return v+h


def verify_files(root):
    expected = catalog()['recipes']
    paths = sorted(root.glob('*.json'))
    if {p.name for p in paths} != set(expected):
        raise ValueError('Missing or unknown hand collision recipes')
    for p in paths:
        if hashlib.sha256(p.read_bytes()).hexdigest() != expected[p.name]:
            raise ValueError('Collision recipe changed: '+p.name)
    return paths


def visible_surfaces(m, body):
    import mujoco as mj
    from .contact_surface import SHAPES
    for j in np.flatnonzero((m.geom_bodyid == body) & (m.geom_group == 1)):
        mat = m.geom_matid[j]
        if (m.mat_rgba[mat,3] if mat >= 0 else m.geom_rgba[j,3]) <= .001:
            continue
        kind = SHAPES[int(m.geom_type[j])]
        v = None
        if kind == 'mesh':
            ix = m.geom_dataid[j]
            a = m.mesh_vertadr[ix]
            v = m.mesh_vert[a:a+m.mesh_vertnum[ix]]
        rot = np.empty(9)
        mj.mju_quat2Mat(rot,m.geom_quat[j])
        yield kind, support(kind,m.geom_pos[j],rot.reshape(3,3),m.geom_size[j],v)


def verify_registration(before, after):
    index = catalog()
    owners = set()
    delta = 0.
    for body in range(before.nbody):
        name = before.body(body).name
        if name not in index['bodies']:
            continue
        # A LIBERO anchor can have a table's name but contain no colliders.
        active = (before.geom_bodyid == body) & ((before.geom_contype|before.geom_conaffinity)!=0)
        if not active.any():
            continue
        ref = index['surfaces'][index['bodies'][name]]
        source = list(visible_surfaces(before,body))
        if len(source) != len(ref):
            raise ValueError('Visible geometry count changed: '+name)
        for (kind,a), (expected, b) in zip(source,ref):
            err = float(np.max(np.abs(a-b)))
            if kind != expected or not np.isfinite(err) or err > index['tolerance_m']:
                raise ValueError(f'Unregistered visible geometry {name}: {err} m')
            delta = max(delta,err)
        owners.add(name)
    mapped = {after.body(after.geom_bodyid[i]).name for i in range(after.ngeom)
              if after.geom(i).name.startswith('padfit_') and not after.geom(i).name.startswith('padfit_skin_')}
    if not owners or owners != mapped:
        raise ValueError('Missing or misplaced collision geometry '+str(owners ^ mapped))
    return delta
