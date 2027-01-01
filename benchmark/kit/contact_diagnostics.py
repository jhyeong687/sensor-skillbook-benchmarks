"""Host-only evidence from computed finger constraints, before any averaging.

The recorder only reads engine arrays. It does not call forward dynamics,
request an observation, filter force values, or signal a contact to a client.
"""
from array import array
from pathlib import Path

import mujoco as mj
import numpy as np

from .compliant_hand import PAD, SHELL, K, S, C, RATIO, FRICTION

COLUMNS = (
    'tick','geom1','geom2','dim','state','dist_m','margin_m',
    'nx','ny','nz','px_m','py_m','pz_m',
    'normal_N','shear1_N','shear2_N','torsion_Nm',
    'mu1','mu2','torsion_m','R_normal','R_shear1','R_shear2',
    'K_normal','B_normal','d','B_shear',
    'vn_m_s','vt1_m_s','vt2_m_s','omega_rad_s',
    'Jn_qacc','Jt1_qacc','Jt2_qacc','Jrot_qacc',
    'aref_n','aref_t1','aref_t2','aref_rot',
    'left_drive_N','right_drive_N',
    't1x','t1y','t1z','t2x','t2y','t2z',
)


class ContactLog:
    def __init__(self, model, geometry, record, *, multiply=None):
        self.m = model
        self.geometry = geometry
        self.index = {model.geom(n).id for n in PAD+SHELL}
        self.drives = [model.actuator('gripper0_gripper_finger_joint'+str(i)).id for i in (1,2)]
        self.buffer = array('d') if record else None
        self.times = array('q', [0]) if record else None
        self.mounts = [model.site('ss_face_'+side).id for side in ('left','right')] if record else []
        self.poses = array('d') if record else None
        self.multiply = mj.mj_mulJacVec if multiply is None else multiply

    @staticmethod
    def validate(d, c, i, layers):
        """Reject a material mismatch. There is deliberately no force threshold."""
        if c.dim != 4 or c.includemargin!=0 or not c.dist < 0:
            raise RuntimeError('Contact is not using the specified finger geometry or margin')
        k,b,imp,_ = d.efc_KBIP.reshape(-1,4)[i]
        dn,dt = d.efc_D[i:i+2]
        bt = d.efc_KBIP.reshape(-1,4)[i+1,1]
        gains = (dn*imp*k*layers, dn*b*layers, dn*layers, dt*bt*layers)
        if not (np.allclose(gains, (K,C,S,C*np.sqrt(RATIO)), rtol=1e-7, atol=1e-9) and
                np.allclose(c.friction[:3],FRICTION[:3],rtol=0,atol=1e-9)):
            raise RuntimeError('Effective finger stiffness or friction changed during the solve')

    def tap(self, tick, d):
        if self.buffer is None and self.geometry!='compliant':
            return
        if self.times is not None and tick != len(self.times)-1:
            raise RuntimeError('Non-contiguous contact evidence')
        # Store poses from this solve rather than a later observation or render.
        if self.poses is not None:
            for j in self.mounts:
                self.poses.extend(d.site_xpos[j])
                self.poses.extend(d.site_xmat[j])
        acc = None
        for c in d.contact:
            i = int(c.efc_address)
            if i < 0:
                continue
            n = int(c.geom1 in self.index)+int(c.geom2 in self.index)
            if n==0:
                continue
            if self.geometry=='compliant':
                self.validate(d,c,i,n)
            if self.buffer is None:
                continue
            if acc is None:
                acc = np.empty(d.nefc,dtype=np.float64)
                self.multiply(self.m,d,acc,d.qacc)
            k,b,imp,_ = d.efc_KBIP.reshape(-1,4)[i]
            if c.dim not in (3,4,6):
                raise RuntimeError('Expected elliptic finger contact rows')
            def first_four(v):
                return (v[i],v[i+1],v[i+2],v[i+3] if c.dim>=4 else 0.)
            self.buffer.extend((tick,c.geom1,c.geom2,c.dim,d.efc_state[i],c.dist,c.includemargin,
                      *c.frame[:3],*c.pos,*first_four(d.efc_force),*c.friction[:3],*d.efc_R[i:i+3],
                      k,b,imp,d.efc_KBIP.reshape(-1,4)[i+1,1],*first_four(d.efc_vel),
                      *first_four(acc),*first_four(d.efc_aref),*d.actuator_force[self.drives], *c.frame[3:]))
        if self.times is not None:
            self.times.append(len(self.buffer)//len(COLUMNS))

    def save(self, folder):
        if self.buffer is None:
            return
        m = self.m
        np.savez_compressed(Path(folder)/'contact-solver.npz',
                            profile=self.geometry, columns=COLUMNS, dt_s=m.opt.timestep,
                            mounts=np.frombuffer(self.poses,dtype='d').reshape(-1,2,12),
                            offsets=np.asarray(self.times,dtype='<i8'),
                            rows=np.frombuffer(self.buffer,dtype='d').reshape(-1,len(COLUMNS)),
                            geom=np.asarray([m.geom(i).name for i in range(m.ngeom)]),
                            body=np.asarray([m.body(i).name for i in m.geom_bodyid]))
