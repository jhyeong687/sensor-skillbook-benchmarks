"""The single Skillbook pad channel. One signed field per solver step.

The clock labels *availability*, relative to the end of reset. A force read
after mj_step belongs to its constraint solve, not a second solve at the new
position. No forward, state mutation, filtering by object, or label access.
"""
from collections import deque
from pathlib import Path

import numpy as np

from .skillbook_touch import SPAN_M, EPS_M, distribute

RATE = 500
WIDTH = {'panda': 25, 'insertion': 11}
SHAPE = (2, 77, 3)
SIDES = ('left', 'right')


class PadWindow:
    """One causal interval. Only a separate recorder can retain earlier values."""
    def __init__(self, kind='panda', *, archive=False):
        self.kind = kind
        self.width = WIDTH[kind]
        self.tick = -1
        self.buf = deque(maxlen=self.width)
        self._host = [] if archive else None

    def append(self, tick, value):
        if type(tick) is not int or tick != self.tick + 1:
            raise RuntimeError('Skipped, duplicate or reordered tactile tick')
        a = np.array(value, dtype='<f4', copy=True, order='C')
        if a.shape != SHAPE or not np.isfinite(a).all():
            raise ValueError('Expected finite left/right × 77 × 3 forces')
        a.setflags(write=False)
        self.buf.append(a)
        if self._host is not None:
            self._host.append(a)
        self.tick = tick

    def check(self, t):
        if (self.tick < 0 or self.tick % self.width or not np.isfinite(t)
                or abs(t - self.tick/RATE) > 1e-8
                or len(self.buf) != (1 if self.tick == 0 else self.width)):
            raise RuntimeError('Incomplete tactile interval or mismatched control clock')

    def packet(self, t):
        self.check(t)
        times = [i/RATE for i in range(self.tick-len(self.buf)+1, self.tick+1)]
        return dict(value=np.stack(self.buf), format='skillbook77', select='all_substeps',
                    layout='time,side,point,axis', sides=['L', 'R'], fields=['Fx', 'Fy', 'Fz'],
                    units='N', span_m=list(SPAN_M[self.kind]), neighbours=3,
                    point_order='kit/layout.csv', kernel_length_m=EPS_M,
                    source='Pad-side contact point, signed local force on each pad including self contact',
                    axis_convention='Fx=U, Fy=V, Fz=positive compression into pad',
                    t_s=times[-1], sample_times_s=times, rate_hz=RATE, age_s=0.,
                    clock='availability after each solve, t=0 is the reset reading',
                    interval_s=self.width/RATE, reset=self.tick == 0)

    def save(self, directory):
        """Trusted host only, on close. Nothing in this file is policy-visible."""
        if self._host:
            ticks = np.arange(len(self._host), dtype='<i4')
            np.savez_compressed(Path(directory)/'contact-raw.npz', tick=ticks,
                                time_s=ticks.astype('<f8')/RATE, force_N=np.stack(self._host),
                                rate_hz=RATE, kind=self.kind, width=self.width)


def _require_axes(quat, expected):
    """Check a compiled reference frame, including both tangent directions."""
    from mujoco import mju_quat2Mat
    basis = np.empty(9)
    mju_quat2Mat(basis, quat)
    if not np.allclose(basis.reshape(3, 3), expected, rtol=0, atol=1e-8):
        raise ValueError('Rotated pad or tactile frame')


class PhysicalPads:
    """Attached to the two existing pad bodies. Never includes the finger shell."""
    def __init__(self, model, kind='panda', *, contact_force=None):
        if contact_force is None:
            from mujoco import mj_contactForce
            contact_force = mj_contactForce
        from mujoco import mjtGeom
        self.force = contact_force
        self.m = model
        self.kind = kind
        self.ids = {}
        self.mounts = []
        if abs(model.opt.timestep - 1/RATE) > 1e-10:
            raise ValueError('Expected the pinned 2 ms physics clock')
        for side, name in enumerate(SIDES):
            if kind == 'panda':
                g = model.geom(f'gripper0_finger{side+1}_pad_collision')
                s = model.site('ss_face_' + name)
                if s.bodyid[0] != g.bodyid[0] or not int(g.contype[0] | g.conaffinity[0]):
                    raise ValueError('Panda pad is misplaced or inactive')
                sign = 1-2*side
                if g.type[0] == mjtGeom.mjGEOM_MESH:
                    from .compliant_hand import validate_tip
                    expected = validate_tip(model, side)
                else:
                    if (g.type[0] != mjtGeom.mjGEOM_BOX or
                            not np.allclose(g.size, [.008,.004,.008], rtol=0, atol=1e-9)):
                        raise ValueError('Panda pad dimensions or attachment mismatch')
                    _require_axes(g.quat, np.diag([-1.,-1.,1.]))
                    expected = g.pos - [0, sign*.004, 0]
                if not np.allclose(s.pos, expected, rtol=0, atol=1e-9):
                    raise ValueError('Panda pad face is displaced')
                _require_axes(s.quat, [[-1.,0,0],[0,0,sign],[0,sign,0]])
                self.ids[g.id] = side
                self.mounts.append((s.id, None, None))
            elif kind == 'insertion':
                b = model.body(name + '_pad').id
                ix = np.flatnonzero((model.geom_bodyid == b) & (model.geom_group == 3))
                p = model.geom_pos[ix]
                if len(ix) != 1024 or np.ptp(p[:, 1]) > 1e-9:
                    raise ValueError('Unexpected physical M3L pad')
                for axis, size in zip((0, 2), SPAN_M[kind]):
                    values = np.unique(p[:, axis])
                    if len(values) != 32 or not np.allclose(np.diff(values), size/32, atol=1e-9, rtol=0):
                        raise ValueError('M3L pad dimensions changed')
                half = [SPAN_M[kind][0]/64, .004, SPAN_M[kind][1]/64]
                if len(np.unique(p,axis=0))!=1024 or not np.allclose(model.geom_size[ix],half,rtol=0,atol=1e-9):
                    raise ValueError('Duplicated or missized M3L collision cells')
                s = model.site('touch_' + name)
                child = int(s.bodyid[0])
                if (model.body_parentid[child] != b or model.body_jntnum[child] != 0 or
                        not np.all(model.geom_type[ix] == mjtGeom.mjGEOM_BOX) or
                        not np.all(model.geom_contype[ix] | model.geom_conaffinity[ix]) or
                        not np.allclose(model.geom_quat[ix,1:], 0, rtol=0, atol=1e-9) or
                        not np.allclose(p.mean(0), [0.,-.0026,.01875], rtol=0, atol=1e-9)):
                    raise ValueError('M3L tactile frame or tile attachment mismatch')
                _require_axes(model.body_quat[child], np.eye(3))
                _require_axes(s.quat, [[1.,0,0],[0,0,1],[0,-1,0]])
                self.ids.update((int(i), side) for i in ix)
                self.mounts.append((s.id, b, p.mean(0)))
            else:
                raise ValueError('Unknown pad mount')

    def pose(self, d, side):
        s, body, mid = self.mounts[side]
        axes = d.site_xmat[s].reshape(3, 3)
        origin = d.site_xpos[s] if body is None else d.xpos[body] + d.xmat[body].reshape(3, 3) @ mid
        return origin, axes

    def read(self, d):
        # MuJoCo's normal points from geom1 to geom2. Its wrench acts on geom2.
        cache = {}
        tmp = np.empty(6)
        sides, locations, vectors = [], [], []
        for i, c in enumerate(d.contact):
            if c.efc_address < 0 or min(c.geom1, c.geom2) < 0:
                continue
            if c.geom1 not in self.ids and c.geom2 not in self.ids:
                continue
            self.force(self.m, d, i, tmp)
            frame = c.frame.reshape(3, 3)
            for geom, sign in ((c.geom1, -1.), (c.geom2, 1.)):
                if geom not in self.ids:
                    continue
                side = self.ids[geom]
                if side not in cache:
                    cache[side] = self.pose(d, side)
                origin, R = cache[side]
                point = c.pos + sign * .5 * c.dist * frame[0]
                sides.append(side)
                locations.append(((point - origin) @ R)[:2])
                vectors.append(sign * (tmp[:3] @ frame @ R))
        return distribute(sides, locations, vectors, self.kind)
