"""Hardware-independent contact messages. NumPy + MuJoCo only.
Maps have [left,right] × elevation × azimuth × [U,V,N], in newtons.
No interpolation to a putative elastomer displacement or contact pressure.
"""
from __future__ import annotations
import numpy as np
from collections import deque
import mujoco as mj
AXES=('U_N','V_N','normal_N')
STAT=AXES+('centroid_u','centroid_v','centroid_valid')
REP=('map','summary','grid8','grid16','grid32','raw')
def rebin(x,n):
    """Exact block sums. Never upsample or invent a fine-scale contact pattern."""
    h,w=x.shape[-3:-1]
    if h!=w or h%n or n<1:raise ValueError('Only integral downsampling is supported')
    return x.reshape(*x.shape[:-3],n,h//n,n,w//n,3).sum((-2,-4),dtype=np.float64).astype('<f4')
def statistics(tax):
    a=np.asarray(tax,dtype=float)
    if a.shape[-1]!=3 or a.shape[-4]!=2:raise ValueError('Expected [...,2,H,W,3]')
    h,w=a.shape[-3:-1];y,x=np.indices((h,w))
    coord=np.stack([2*(x+.5)/w-1,2*(y+.5)/h-1],axis=-1)
    f=a.sum((-3,-2))
    pos=np.maximum(a[...,2],0)
    N=pos.sum((-2,-1))[...,None]
    valid=N>=.01
    center=(pos[...,None]*coord).sum((-3,-2))/np.maximum(N,1e-9)
    return np.concatenate([f,np.where(valid,center,0.),valid.astype(float)],axis=-1).astype('<f4')
def from_m3l(native):
    """Rearrange axes only. This original value can still have version-dependent signs."""
    a=np.asarray(native)
    if a.shape!=(6,32,32):raise ValueError(a.shape)
    return a.reshape(2,3,32,32)[::-1].transpose(0,2,3,1).copy()
def reconstruct(model,data,site_names,n,half_fov,*,legacy=False):
    """Independently re-bin active solver contacts in the optical site frame.
    Only for the gamma=0 angular convention. No pose, id or judge fields in the output.
    """
    out=np.zeros((2,n,n,3));stats=np.zeros((2,3),int)
    sites=[data.site(name) for name in site_names]
    weld=model.body_weldid[model.site_bodyid[[s.id for s in sites]]]
    w=model.body_weldid
    axes=model.geom_bodyid
    gx,gy=[np.linspace(-1.,1.,n+1)*angle*np.pi/180 for angle in half_fov]
    work=np.zeros(6)
    for i,con in enumerate(data.contact):
        if con.efc_address<0 or min(con.geom1,con.geom2)<0:continue
        b1,b2=int(axes[con.geom1]),int(axes[con.geom2])
        for side in range(2):
            if w[b1]!=weld[side] and w[b2]!=weld[side]:continue
            site=sites[side];rot=site.xmat.reshape(3,3)
            x,y,z=rot.T@(con.pos-site.xpos)
            a,b=np.arctan2(x,-z),np.arctan2(y,np.hypot(x,z))
            u=np.searchsorted(gx,a,side='left')-1
            v=np.searchsorted(gy,b,side='left')-1
            stats[side,0]+=1
            if u<0 or v<0 or u>=n or v>=n:continue
            stats[side,1]+=1
            mj.mj_contactForce(model,data,i,work)
            flip=weld[side]<max(b1,b2) if legacy else weld[side]==w[b1]
            stats[side,2]+=int((weld[side]<max(b1,b2))!=(weld[side]==w[b1]))
            out[side,v,u]+=(-1 if flip else 1)*(rot.T@(con.frame.reshape(3,3).T@work[:3]))
    return out,stats
def sample_indices(grids,k,when):
    n=len(grids)
    if not n:raise ValueError('No frames')
    if when=='latest':return np.array([n-1])
    if when=='all':return np.arange(n)
    if type(k) is not int or not 1<=k<=32:raise ValueError('k must be 1..32')
    k=min(k,n)
    if when=='uniform':return np.floor((np.arange(k)+.5)*(n/k)).astype(int)
    if when not in ('event','peak'):raise ValueError('Unknown temporal selector')
    z=np.asarray(grids)[...,2]
    load=z.sum(axis=-1,dtype=np.float64) if z.ndim==3 else z.sum((-1,-2))
    if when=='peak':
        return np.array([b[np.argmax(load[b].max(1))] for b in np.array_split(np.arange(n),k)])
    found=[];active=False
    for j,z in enumerate(load.min(1)):
        if (not active and z>=.20) or (active and z<=.10):
            found.append(j);active=not active
            if len(found)==k:break
    for j in range(n-1,-1,-1):
        if len(found)>=k:break
        if j not in found:found.append(j)
    return np.array(sorted(found))
class Buffer:
    """Timestamped observation buffer. Never consult samples from after the addressed move."""
    def __init__(self,name,n,hz,raw_layout,history=3.05):
        self.name=name;self.n=n;self.hz=float(hz);self.layout=raw_layout
        self.data=deque(maxlen=round(history*hz)+3)
    def append(self,t,grid,raw):
        a=np.asarray(grid)
        if self.data and t<=self.data[-1][0]:raise ValueError('Non-monotone tactile clock')
        if a.shape!=(2,self.n,self.n,3) or not np.isfinite(a).all():raise ValueError('Invalid tactile frame')
        self.data.append((float(t),a.astype('<f4'),np.asarray(raw).copy()))
    def options(self,opts):
        if not isinstance(opts,dict) or not set(opts)<=set(('format','select','window_ms','k')):raise ValueError('Unknown tactile option')
        fmt=opts.get('format','map');q=opts.get('select','latest');win=opts.get('window_ms',250);k=opts.get('k',3)
        if fmt not in REP or q not in ('latest','all','uniform','peak','event'):raise ValueError('Unknown tactile format or time rule')
        if fmt.startswith('grid') and int(fmt[4:])>self.n:raise ValueError('This sensor does not support that resolution')
        if type(win)!=int or not 1<=win<=1000 or type(k)!=int or not 1<=k<=32:raise ValueError('Use window_ms=1..1000, k=1..32')
        return fmt,q,win,k
    def packet(self,t,now=None,**opts):
        fmt,q,win,k=self.options(opts)
        rows=[x for x in self.data if x[0]<=t+1e-8]
        if not rows or abs(rows[-1][0]-t)>1e-6:raise ValueError('No tactile sample at this time in buffer')
        if q=='latest':rows=rows[-1:]
        else:rows=[x for x in rows if x[0]>t-.001*win+1e-8]
        # The selector sees the same signed Fz values as the requested stream.
        points=fmt=='raw' and rows[0][2].shape==(2,77,3)
        ids=sample_indices([x[2 if points else 1] for x in rows],k,q)
        x=np.stack([rows[i][2 if fmt=='raw' else 1] for i in ids])
        times=[round(rows[i][0],8) for i in ids]
        meta=dict(source=self.name,format=fmt,select=q,units='N',t_s=times[-1],
              age_s=round((now if now is not None else t)-times[-1],8),rate_hz=self.hz,
              sample_times_s=times,local_window_samples=len(rows),sides=['L','R'],
              layout='side,row(+V),column(+U),axis',fields=list(AXES),
              convention='local U,V tangents. Positive normal is compression. Values are solver forces, not pressure.')
        if fmt=='raw':
            meta.update(layout=self.layout,convention='Original backend array, axes and signs as supplied by its sensor. See the card.')
            for a in ('fields','sides'):meta.pop(a,None)
        elif fmt=='summary':
            x=statistics(x);meta.update(fields=list(STAT),layout='side,field',
              units='first 3 in N, normalized positive-normal centroid in [-1,1], 0/1 validity')
        elif fmt.startswith('grid'):x=rebin(x,int(fmt[4:]))
        if q=='latest':x=x[0]
        else:meta['layout']='time,'+meta['layout']
        return dict(value=np.ascontiguousarray(x),**meta)
