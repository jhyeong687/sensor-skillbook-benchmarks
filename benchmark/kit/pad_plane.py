"""Read-only Panda pad projection. The solve already ran; the observer cannot apply a force.
The contact point on the pad side is reconstructed from the MJ midpoint and signed gap.
A cell stores the resultant of contacts whose projection is in that cell. This is NOT a
model of elastomer deformation or a pressure distribution. Edge/back contacts retain
their U,V coordinates. A separate mask indicates these projected contacts to avoid
mistaking them for a broad inner-face imprint. No object or success labels are read.
"""
from collections import deque
import mujoco as mj
import numpy as np
from .tactile import Buffer
from .config import TAC
from .skillbook_touch import distribute, describe_packet
from .contact_surface import pad_pose
class PadPlane(Buffer):
    def __init__(self,m):
        super().__init__('Panda pad contact projection',32,100,'side,row(+V),column(+U),component')
        self.ids=[m.geom(g).id for g in TAC['anchors']]
        if not np.allclose(m.geom_size[self.ids],[.008,.004,.008],rtol=0,atol=1e-9):raise ValueError('Panda pad size mismatch')
        self.flags=deque(maxlen=self.data.maxlen)
    def read(self,m,d):
        a=np.zeros((2,32,32,3));flags=[False,False];outside=[False,False]
        tmp=np.zeros(6);pose=[None,None]
        side_ids=[];uv=[];forces=[]
        for i,c in enumerate(d.contact):
            if c.efc_address<0 or min(c.geom1,c.geom2)<0:continue
            for own,direction in ((c.geom1,-1.),(c.geom2,1.)):
                if own not in self.ids:continue
                side=self.ids.index(own)
                if pose[side] is None:pose[side]=pad_pose(m,d,own,self.ids[1-side])
                origin,R=pose[side]
                mat=c.frame.reshape(3,3)
                mj.mj_contactForce(m,d,i,tmp)
                force=direction*(R.T@(mat.T@tmp[:3]))
                side_ids.append(side)
                uv.append((R.T@(c.pos-origin))[:2])
                forces.append(force)
                at=R.T@(c.pos+direction*.5*c.dist*mat[0]-origin)
                u,v,n=at
                if abs(force).max()>1e-6:
                    flags[side]|=bool(abs(n+.004)>.00025)
                    outside[side]|=bool(max(abs(u),abs(v))>.00800001)
                x=min(31,max(0,int(np.floor(2000*(u+.008)))))
                y=min(31,max(0,int(np.floor(2000*(v+.008)))))
                a[side,y,x]+=force
        self._skillbook=distribute(side_ids,uv,forces)
        return a,flags,outside
    def push(self,tick,g):
        a,other,outside=self.read(g.m,g.d)
        self.append(tick*.002,a,self._skillbook)
        self.flags.append((round(tick*.002,8),(other,outside)))
        return a
    def packet(self,t,now=None,**opt):
        out=super().packet(t,now,**opt)
        if opt.get('format')=='raw':return describe_packet(out,'panda')
        helper=dict(self.flags)
        out.update(format='pad_grid',cell_pitch_m=.0005,projected_away_from_face=[helper[s][0] for s in out['sample_times_s']],
                   edge_clamped=[helper[s][1] for s in out['sample_times_s']],
                   convention='U,V: 16 mm square pad tangent plane. 0.5 mm bins. Resultants of solver contacts on the pad body only. All faces projected, including self contacts. Positive N points away from other finger. No pressure or material model.')
        return out
def choose(observer,r,options):
    if options.get('format')=='skillbook77':
        return r.pad_plane,{**options,'format':'raw'}
    if options.get('format')=='pad_grid':
        return r.pad_plane,{**options,'format':'map'}
    from .local_contact import choose as prior
    return prior(observer,r,options)

