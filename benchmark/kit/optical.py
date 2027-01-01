"""Illustrative, fixed optical renderer for *geometric overlap*, never force.
Inputs: two float 32 x 32 pad fields (m), two validity bits. Output: uint8 RGB
in pad (+v,+u) order and validity. Invalid pads are black payloads that must be
masked by the consumer. No object, goal, force, material label or future sample.
Conceptual background: Gomes et al., https://arxiv.org/abs/2101.07169 .
This uncalibrated renderer is independent of GelSight products, FOTS and Taxim.
"""
import numpy as np
from scipy.ndimage import gaussian_filter

def optical(depth_m,valid):
    z=np.asarray(depth_m,dtype=np.float64)
    if z.shape!=(2,32,32) or not np.isfinite(z).all() or (z<0).any():
        raise ValueError('Expected 2 x 32 x 32 nonnegative distances in metres')
    ok=np.asarray(valid)
    if ok.dtype!=np.bool_ or ok.shape!=(2,):
        raise ValueError('Expected 2 validity bits')
    # An illustrative length scale of 0.45 mm and edge extension. Zero
    # standard deviation along the first axis prevents cross-pad leakage.
    pitch=.0005
    h=gaussian_filter(z,(0,.00045/pitch,.00045/pitch),mode='nearest')
    dv,du=np.gradient(h,pitch,pitch,axis=(1,2))
    # A simple inward indentation h is z=-h in the lighting frame.
    normals=np.stack([du,dv,np.ones_like(du)],axis=-1)
    normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    # Three oblique unit lights 120 degrees apart. Fixed exposure across all
    # times and scenes, with black level, Lambertian and Phong terms.
    a=np.deg2rad([0.,120.,240.])
    lights=np.stack([np.cos(a),np.sin(a),.31*np.ones(3)],axis=1)
    lights/=np.linalg.norm(lights,axis=1,keepdims=True)
    diffuse=np.maximum(normals@lights.T,0.)
    specular=np.maximum(2.*normals[...,2:]*diffuse-lights[:,2],0.)**12
    values=.074+.96*diffuse+.16*specular
    rgb=np.rint(np.clip(values,0,1)*255.).astype(np.uint8)
    rgb[~ok]=0
    return rgb,ok.copy()

if __name__=='__main__':
    z=np.zeros((2,32,32))
    valid=np.array([True,True])
    flat,_=optical(z,valid)
    assert flat.min()==flat.max() and flat[0,0,0,0]>0
    z[0,10:24,7:18]=.00033
    a,_=optical(z,valid)
    assert a.shape==(2,32,32,3) and a.dtype==np.uint8
    assert np.any(a[0]!=flat[0]) and np.array_equal(a[1],flat[1])
    b,ok=optical(z,~valid)
    assert (b==0).all() and not ok.any()
    assert np.array_equal(a[0],optical(z[::-1],valid)[0][1])
    print('Optical array checks passed')
