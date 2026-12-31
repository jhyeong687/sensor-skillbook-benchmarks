"""Collect two passive observations for fitting a visual alignment and query gate.
Only initial RGB, optional second RGB and ordinary proprioception are exposed.
The offset supervised training label is never passed to the evaluation actor.
"""
from m3l_check import gym,tactile_envs,BASE
from pathlib import Path
import numpy as np, time, argparse,json
ID=('square','vertical','horizontal','trapezoidal')
OOD=('triangle','rhombus')
def create(objs=ID):
    # Native touch mode is equivalent to vision_and_touch without rendering
    # every step. env.render() is called only when the skill is issued.
    return gym.make('tactile_envs/Insertion-v0',state_type='touch',symlog_tactile=False,objects=list(objs))
def action(x,y,z):
    return np.array([x/.2,y/.2,(z-.09)/.21],dtype=np.float32)
def reset(e,seed):
    if hasattr(e.unwrapped,'renderer'):e.unwrapped.renderer.close()
    obs,_=e.reset(seed=int(seed))
    return obs
def rgb(e):
    return np.rint(e.unwrapped.render()*255).astype('uint8')
def clear(e):
    # Shift away at the same height for an unoccluded second view.
    for _ in range(30):
        obs,_,done,trunc,_=e.step(action(-.078,.055,0.))
        if done or trunc:raise RuntimeError('unexpected terminal in free space')
def close(e):
    e.unwrapped.renderer.close();e.close()
def acquire(out,first,count):
    out=Path(out);out.mkdir(exist_ok=True,parents=True)
    e=create()
    begin=time.perf_counter()
    try:
        for i in range(count):
            seed=i+first
            path=out/f'{seed}.npz'
            if path.exists():continue
            reset(e,seed)
            b=e.unwrapped
            prop=b.get_proprio()
            im=rgb(e)
            clear(e)
            second=rgb(e)
            np.savez_compressed(path,first=im,second=second,prop=prop,
                                label=np.r_[b.offset_x,b.offset_y]*1000)
            if i%10==0:print(i,seed,round(time.perf_counter()-begin,2),flush=True)
    finally:close(e)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--out',default='train_m3l')
    a.add_argument('--first',type=int,default=10100)
    a.add_argument('--count',type=int,default=384)
    v=a.parse_args();acquire(v.out,v.first,v.count)
