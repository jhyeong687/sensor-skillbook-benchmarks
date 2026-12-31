"""Matched static temperature intervention within the published LIBERO kitchen.
The RGB-only control uses the identical image and fixed choice, never ground truth.
"""
from .bench import make,reset,states,BOWLS,LOCAL
from .optics import Views,Thermal
from .policy import locate,read_thermal
import hashlib, json, csv, time
import numpy as np
from pathlib import Path

def conditions(seed):
    rng=np.random.default_rng(75001+seed)
    temps=np.array([rng.uniform(35,40),rng.uniform(21,24),rng.uniform(10,15)])
    if rng.integers(2):temps[[1,2]]=temps[[2,1]]
    return temps

def surfaces(values):
    return {f"akita_black_bowl_{i+1}_main":(float(t),.94) for i,t in enumerate(values)}

def run(out,count=50):
    out=Path(out);out.mkdir(exist_ok=True,parents=True)
    env=make()
    data=states(BOWLS[0])
    m=env.sim.model._model;d=env.sim.data._data
    camera=Views(m,d)
    rows=[]
    try:
        for j,state in enumerate(data[:count]):
            obs=reset(env,state)
            frame=camera.read('look_left')
            rgb_key=hashlib.sha256(frame.tobytes()).hexdigest()
            try:
                b,p=locate(frame)
            except ValueError as exc:
                b,p=None,None
                print(j,exc,flush=True)
            for k in range(3):
                th=Thermal(m,d,seed=2570+j)
                th.set_surfaces(surfaces(np.roll(conditions(j),k)))
                raw=th.capture()
                after=camera.read('look_left')
                assert np.array_equal(frame,after)
                scores=read_thermal(b,raw) if b is not None else None
                pick=int(np.argmax(scores)) if scores is not None else -1
                cold=int(np.argmin(scores)) if scores is not None else -1
                row=dict(layout=j,hot=k,cold=int(np.argmin(np.roll(conditions(j),k))),rgb_sha=rgb_key,
                         rgb_pick=1,heat_pick=pick,cold_pick=cold,
                         # Evaluator-only geometry error, computed AFTER prediction.
                         worst_bowl_mm=float(max(np.linalg.norm(pos-obs[f'akita_black_bowl_{n+1}_pos'][:2])*1000 for n,pos in enumerate(b))) if b is not None else None,
                         plate_mm=float(np.linalg.norm(p-obs['plate_1_pos'][:2])*1000) if p is not None else None,
                         **{f'median{i}_C':round(float(s),2) for i,s in enumerate(scores if scores is not None else [np.nan]*3)})
                rows.append(row)
            if j%10==0:print('layout',j,flush=True)
    finally:
        camera.close()
        env.close()
    with open(out/'heat_by_layout.csv','w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    stats=dict(layouts=len(rows)//3,trials=len(rows),warm_correct=sum(r['heat_pick']==r['hot'] for r in rows),
               cold_correct=sum(r['cold_pick']==r['cold'] for r in rows),
               rgb_constant_correct=sum(r['rgb_pick']==r['hot'] for r in rows),
               matches_identical_rgb=True,missing=sum(r['heat_pick']<0 for r in rows))
    (out/'heat_summary.json').write_text(json.dumps(stats,indent=2))
    print(stats)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--out',default='results')
    p.add_argument('--layouts',type=int,default=50)
    args=p.parse_args()
    run(args.out,args.layouts)
