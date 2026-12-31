"""Online 32 × 32 surface adapter. Analytic equivalent of the 3.9 plate depth on box and cylinder contacts.
 No object identities, task labels, extents or transforms are delivered.
"""
from collections import deque
from .field import sample_plate,force_map
from .contact_surface import extract
from .tactile import Buffer
from .config import TAC
import numpy as np
class SurfaceBuffer(Buffer):
    def __init__(self,model,refine=True):
        super().__init__('Panda geometric plate, analytic cross-check with MuJoCo 3.9 mjSENS_TACTILE',32,100,'side[L,R],row(+V),column(+U)')
        self.ids=[model.geom(g).id for g in TAC['anchors']]
        self.support=deque(maxlen=self.data.maxlen)
        self.refine=refine;self.subgrid=deque(maxlen=self.data.maxlen)
    def push(self,tick,grid,unused):
        self.record(tick,extract(grid.m,grid.d,self.ids))
    def record(self,tick,pairs):
        depth=np.zeros((2,32,32),dtype='<f4')
        loads=np.zeros((2,32,32,3),dtype='<f4')
        ok=[True,True];quadrature=[32,32]
        for p in pairs:
            side=p['side']
            if p['kind'] not in ('cylinder','box','capsule','sphere','plane'):
                ok[side]=False;continue
            a,used=sample_plate(p,self.refine)
            quadrature[side]=max(used,quadrature[side])
            if a.max()==0 and np.max(abs(p['load']))>1e-6:
                ok[side]=False;continue
            np.maximum(depth[side],a,out=depth[side])
            loads[side]+=force_map(a,p['load'])
        self.append(tick*.002,loads,depth)
        self.support.append((round(tick*.002,8),ok))
        self.subgrid.append((round(tick*.002,8),quadrature))
    def packet(self,t,now=None,**opts):
        out=super().packet(t,now,**opts)
        out.update(model='Geometric overlap of sampled pad face, 0.5 mm pitch. Inferred loads use linear depth normalization per contacting pair. Angular moments are not matched.',
                   cell_pitch_m=.0005)
        supported=dict(self.support)
        out['covered']=[supported[t] for t in out['sample_times_s']]
        supported=dict(self.subgrid)
        out['quadrature_width']=[supported[t] for t in out['sample_times_s']]
        out['sampling']='32 center samples per dimension. For a loaded but empty face, 128 or 256 subgrid sampling with block means and an explicit width flag.'
        if out['format']=='raw':
            out.update(units='m',sides=['L','R'],convention='Nonnegative geometric penetration sampled at the pad face. No soft material calibration.')
        else:out['convention']='U,V,N solver resultants distributed in proportion to penetration. Estimated cell loads only. No pressure calibration.'
        return out
def choose(observer,r,options):
    request=options.copy()
    # Expose the original angular force bins and the geometric surface as
    # alternate representations of the same skill, never an eighth channel.
    kind=request.get('format','map')
    if kind=='wrench':
        request['format']='raw'
        return r.wrench,request
    if kind in ('imprint','load32'):
        if not getattr(r,'surface',None):raise ValueError('imprint/load32 require the Panda plate observer')
        request['format']='raw' if kind=='imprint' else 'map'
        return r.surface,request
    if r.backend=='surface32':return r.surface,request
    return observer.window,request
