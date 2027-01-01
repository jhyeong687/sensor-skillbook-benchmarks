"""Contact-only simulated tactile observation from three rigid gripper links.

Fingers include both housing and inner pad. Hand includes base collisions.
The internal accumulator includes force, moment and mutual contacts. The v3 link packet exposes only force.
No object ids, geometry names, target state, reward, event truth or split IDs.
This is not an uncompensated force-torque transducer or a pressure image.
"""
import mujoco as mj,numpy as np
from .tactile import Buffer
from .config import TAC
from .contact_mount import mount_bases,palm_residual
class GripperResultants(Buffer):
    def __init__(self,m,mounted=False):
        self.mounted=mounted;self.last_wrist=None
        super().__init__('Panda contact-only link resultants',1,100,'link[L,R,hand],Fx,Fy,Fz,Tx,Ty,Tz')
        self.pads=[m.geom(z).id for z in TAC['anchors']]
        self.base=m.geom('gripper0_hand_collision').id
        self.links=np.full(m.nbody,-1,dtype=int)
        for b in range(m.nbody):
            name=m.body(b).name
            if not name.startswith('gripper0_'):continue
            self.links[b]=0 if 'leftfinger' in name or 'joint1_tip' in name else 1 if 'rightfinger' in name or 'joint2_tip' in name else 2
        self.by_geom=self.links[m.geom_bodyid]
        assert list(self.by_geom[self.pads])==[0,1] and self.by_geom[self.base]==2
        assert all(self.by_geom[m.geom('gripper0_finger'+str(i+1)+'_collision').id]==i for i in range(2))
        self.hand=int(m.geom_bodyid[self.base])
        self.bodies=[np.where(self.links==i)[0] for i in range(3)]
    def measure(self,m,d,diagnostic=False):
        # Net observed vectors about the centre of each pad and the hand body.
        origins=[d.geom_xpos[q] for q in self.pads]+[d.xpos[self.hand]]
        rotations=[d.geom_xmat[q].reshape(3,3) for q in self.pads]
        # FOV basis on the two faces. Pad local second axis differs by side.
        dirs=[q[:,0] for q in rotations]
        normals=[origins[0]-origins[1],origins[1]-origins[0]]
        rot=[]
        for n,u in zip(normals,dirs):
            n=n/np.linalg.norm(n);v=u-(u@n)*n;v=v/np.linalg.norm(v)
            rot.append(np.column_stack([v,np.cross(n,v),n]))
        rot.append(d.xmat[self.hand].reshape(3,3))
        if self.mounted:
            rot=mount_bases(d,origins[:2],rot)
            wrist=np.zeros(3)
        field=np.zeros((3,6));tmp=np.empty(6)
        # Wrenches include pad-to-pad contacts. The diagnostic partner split
        # below is never used as an observation or to weight the packet.
        outside=np.zeros((3,6)) if diagnostic else None
        for i,c in enumerate(d.contact):
            if c.efc_address<0 or min(c.geom1,c.geom2)<0:continue
            a,b=self.by_geom[c.geom1],self.by_geom[c.geom2]
            if a==b:continue
            if a<0 and b<0:continue
            mj.mj_contactForce(m,d,i,tmp)
            axes=c.frame.reshape(3,3).T;f=axes@tmp[:3];torque=axes@tmp[3:]
            # A wrist section sees only forces crossing the gripper boundary.
            # Opposed finger-finger contacts are internal and cancel at the wrist.
            if self.mounted and (a<0)!=(b<0):
                wrist+=f if a<0 else -f
            for hand,other,sign in [(a,c.geom2,-1.),(b,c.geom1,1.)]:
                if hand<0:continue
                R=rot[hand].T
                reading=np.r_[R@f,R@(torque+np.cross(c.pos-origins[hand],f))]*sign
                field[hand]+=reading
                if diagnostic and not m.body(m.geom_bodyid[other]).name.startswith(('robot','gripper')):
                    outside[hand]+=reading
        if self.mounted:
            self.last_wrist=rot[2].T@wrist
            palm=palm_residual(self.last_wrist,field[:2,:3],rot)
            # This direct sum is an internal consistency check only.
            if not np.allclose(palm,field[2,:3],atol=1.e-7,rtol=1.e-9):
                raise ValueError('Inconsistent force balance across the three sections')
            field[2,:3]=np.where(abs(palm)<1.e-10,0.,palm)
        if not diagnostic:return field
        # Cross-check using the engine's post-constraint external wrench.
        # These LIBERO scenes have no user-applied body forces or equalities
        # acting on the hand. The check is never invoked by the policy adapter.
        mj.mj_rnePostConstraint(m,d)
        engine=np.zeros_like(field)
        for h,group in enumerate(self.bodies):
            for b in group:
                w=d.cfrc_ext[b];root=d.subtree_com[m.body_rootid[b]]
                engine[h,:3]+=rot[h].T@w[3:]
                engine[h,3:]+=rot[h].T@(w[:3]+np.cross(root-origins[h],w[3:]))
        return field,outside,engine
    def add(self,tick,f):
        scalar=np.zeros((2,1,1,3))
        scalar[:,0,0,2]=np.linalg.norm(f[:2,:3],axis=1)
        self.append(tick*.002,scalar,f.astype('<f4'))
    def push(self,tick,grid,unused=None):
        self.add(tick,self.measure(grid.m,grid.d))
    def packet(self,t,now=None,**opts):
        x=super().packet(t,now,**opts)
        x.update(format='wrench',units='N, N m',links=['left_finger','right_finger','hand'],
            fields=['Fx','Fy','Fz','Tx','Ty','Tz'],
            convention='Synthetic contact resultants, including mutual contact. Finger axes U,V,N at the pad center. Hand axes at hand-body origin. No gravity or inertial terms. No attribution to other bodies.',
            selection='Peak and bilateral event use the force norm of each finger. The hand is output but never used by these two time selectors.')
        return x
