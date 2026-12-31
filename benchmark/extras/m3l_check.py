"""Installation and tactile I/O diagnostic only. Uses the known goal and does
not constitute a blind policy, benchmark result or PaXini calibration.
"""
import sys,os,csv,time,json
from pathlib import Path
import numpy as np
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,os.environ.get('M3L_SRC',str(BASE/'ext/tactile_envs')))
import gymnasium as gym
import tactile_envs,mujoco
def project(tactile):
    # Official M3L output is (R_x,R_y,R_z,L_x,L_y,L_z) with symlog disabled.
    # Reorder sides. In-plane and shear orientations still need calibration.
    coords=np.loadtxt(BASE/'kit/layout.csv',delimiter=',')
    v,u=np.mgrid[1:-1:32j,-1:1:32j]
    p=np.column_stack([u.ravel(),v.ravel()])
    q=((p[:,None]-coords)**2).sum(2).argmin(1)
    raw=tactile.reshape(2,3,-1)[::-1].transpose(0,2,1)
    out=np.zeros((2,len(coords),3))
    for s in (0,1):np.add.at(out[s],q,raw[s])
    assert np.allclose(out.sum(1),raw.sum(1),atol=1e-7)
    return out

def run(out,seed,shift):
    e=gym.make('tactile_envs/Insertion-v0',state_type='vision_and_touch',symlog_tactile=False)
    base=e.unwrapped
    try:
        obs,_=e.reset(seed=seed)
        print('reset',obs['image'].shape,obs['tactile'].shape,'z',base.init_z,base.offset_x,base.offset_y,'pos',base.mj_data.qpos[-7:-4])
        x=base.offset_x+shift*.001;y=base.offset_y
        trace=[];touch=[];frames=[];starts=base.mj_data.time
        t0=time.perf_counter()
        for t in range(130):
            z=-.112*np.clip((t-40)/45,0,1)
            action=np.array([x/.2,y/.2,(z-.09)/.21],dtype=np.float32)
            obs,_,done,trunc,inf=e.step(action)
            raw=obs['tactile'].copy()
            trace.append([t,*base.mj_data.qpos[-7:-4],*(abs(raw).sum((1,2))),int(inf['is_success'])])
            touch.append(raw)
            frames.append(obs['image'].copy())
            if done or trunc:break
        proj=np.array([project(raw) for raw in touch])
        r=dict(seed=seed,bias_mm=shift,goal_state_used=True,calls=len(trace),wall_s=round(time.perf_counter()-t0,3),
               elapsed_sim_s=round(base.mj_data.time-starts,4),success=bool(trace[-1][-1]),
               observed_nonzero=sum(np.any(r) for r in touch).item(),raw_shape=list(raw.shape),rgb_shape=list(frames[-1].shape),
               max_sum_error=float(abs(proj.sum(2)-np.asarray(touch).reshape(len(touch),2,3,-1)[:,::-1].sum(-1)).max()))
        print(r)
        prefix=f'm3l_s{seed}_x{shift}'
        np.savez_compressed(out/(prefix+'.npz'),projected=proj.astype('f4'),image=np.asarray(frames),tactile=np.asarray(touch,dtype='f4'),trace=np.array(trace))
        (out/(prefix+'.json')).write_text(json.dumps(r,indent=2))
    finally:
        base.renderer.close()
        e.close()
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser()
    a.add_argument('--out',default='results')
    a.add_argument('--seed',type=int,default=42)
    a.add_argument('--bias',type=int,default=0)
    x=a.parse_args()
    out=Path(x.out);out.mkdir(parents=True,exist_ok=True)
    run(out,x.seed,x.bias)
