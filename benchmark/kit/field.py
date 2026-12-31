"""Plate coordinates, analytic primitive distance and a force-conserving visualization.
This file is shared by the real-time process and the independent MuJoCo 3.9 check.
"""
from functools import lru_cache
import numpy as np
@lru_cache(None)
def plate(n):
    # Compiled MuJoCo built-in plate vertices are stored as float32, centered
    # at half-cell offsets. Face is at -4 mm in the U,V,N sensor coordinate system.
    a=(np.arange(n)+.5)*(.016/n)-.008
    x,y=np.meshgrid(a,a)
    p=np.column_stack((x.ravel(),y.ravel(),np.full(x.size,-.004)))
    return p.astype('f4').astype(float)
def distances(pair,xyz):
    x=(xyz-pair['rel_p'])@pair['rel_R'];r=pair['radius'];kind=pair['kind']
    if kind=='box':
        q=abs(x)-r
    elif kind=='cylinder':
        q=np.column_stack((np.linalg.norm(x[:,:2],axis=1)-r[0],np.abs(x[:,2])-r[1]))
    elif kind=='sphere':return np.linalg.norm(x,axis=1)-r[0]
    elif kind=='capsule':
        x[:,2]-=np.clip(x[:,2],-r[1],r[1])
        return np.linalg.norm(x,axis=1)-r[0]
    elif kind=='plane':return x[:,2]
    else:raise ValueError('No analytic sensor for this geometry')
    return np.linalg.norm(np.maximum(q,0),axis=1)+np.minimum(q.max(1),0.)
def sensor_field(pair,n=32):
    return np.maximum(-distances(pair,plate(n)),0).reshape(n,n)
def force_map(depth,force):
    """Force proxy using a common linear, normalized penetration profile.
    Missing surface sites never fabricate a load. This does not conserve torque.
    """
    x=np.asarray(depth,dtype=float)
    denom=x.sum((-1,-2),keepdims=True)
    w=np.divide(x,denom,out=np.zeros_like(x),where=denom>0)
    return (w[...,None]*np.asarray(force)[...,None,None,:]).astype('<f4')

def sample_plate(pair,refine=True):
    depth=sensor_field(pair,32)
    used=32
    # An active solver pair may touch only the corner between two sample
    # centers. When the primary lattice is empty, integrate subcell samples.
    if not np.any(depth) and np.max(abs(pair['load']))>1e-6 and refine:
        for n in (128,256):
            used=n
            sub=sensor_field(pair,n)
            if np.any(sub):
                u=n//32
                depth=sub.reshape(32,u,32,u).mean((1,3))
                break
    return depth.astype('<f4'),used
