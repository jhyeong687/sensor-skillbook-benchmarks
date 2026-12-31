"""Run stock LIBERO goals. The temperature prompt is an auxiliary intervention.
A deterministic visual servo consumes one initial frame plus robot proprioception.
No task name, object pose, reward, object id, seed, or goal flags enter the controller.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, time
from pathlib import Path
import numpy as np
from .bench import BOWLS, make, reset, states
from .policy import locate, select_bowl, read_thermal, waypoints, control, proprio
from .scenes import conditions, surfaces
from .sense import Rig, NAMES
from .optics import Views, Thermal

def sha(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()

def select(view,heat,prompt):
    bowls,plate=locate(view)
    pick=select_bowl(bowls,heat,prompt)
    return pick,waypoints(bowls[pick],plate,pick)

def run_one(e,views,goal,j,mode,trace=None):
    native=mode=='native'
    source=goal if native else 0
    p=proprio(reset(e,states(BOWLS[source])[j]))
    before=sha(e.get_sim_state())
    rgb=views.read('look_left')
    heat=None
    if mode in ('thermal','mismatch'):
        th=Thermal(views.m,views.d,seed=2570+j)
        vals=np.roll(conditions(j),goal+int(mode=='mismatch'))
        th.set_surfaces(surfaces(vals))
        heat=th.capture()
    # In RGB-only trials equal images force a fixed slot choice. This is not a learned policy.
    prompt=['front','middle','back'][goal] if native else ('middle' if mode=='rgb_fixed' else 'warmest')
    result=dict(mode=mode,layout=j,source_slot=source,judge_slot=goal,
                start_state_sha=before,rgb_sha=sha(rgb),heat_sha=sha(heat) if heat is not None else '',
                predicted=-1,selected=0,success=0,first_success_step=-1,released_stable=0,
                final_open_mm=0.,issued=0,action_sha='',final_state_sha='',failure='')
    try:
        chosen,(rot,phases)=select(rgb,heat,prompt)
    except ValueError as exc:
        result['failure']=str(exc)
        return result
    result.update(predicted=chosen,selected=int(chosen==goal))
    actions=[]; final=[]
    for dest,n,g,phase in phases:
        for i in range(n):
            a=control(p,rot,dest,g)
            o,_,done,_=e.step(a)
            actions.append(a)
            p=proprio(o)
            # The first success is the official observation. Continuing after it is only
            # an offline diagnostic of release and stability, without success feedback.
            if done and not result['success']:
                result.update(success=1,first_success_step=len(actions))
            if phase=='withdraw':
                gap=float(np.diff(p["robot0_gripper_qpos"])[0]*-1000)
                final.append(bool(done and gap>60))
            if trace is not None:
                trace(e,phase,i,a,p,bool(done))
    result.update(released_stable=int(all(final[-10:])),final_open_mm=round(gap,3),
                  issued=len(actions),action_sha=sha(np.stack(actions)),final_state_sha=sha(e.get_sim_state()))
    if not result['success']:result['failure']='wrong slot' if not result['selected'] else 'motion'
    return result

def batch(args):
    path=Path(args.out);path.mkdir(exist_ok=True,parents=True)
    e=make(BOWLS[args.slot])
    v=Views(e.sim.model._model,e.sim.data._data)
    start=time.monotonic()
    try:
        with (path/f'rollouts_{args.slot}.csv').open('w',newline='') as fp:
            writer=None
            for mode in args.modes:
                lo,hi=args.start,args.end
                for j in range(lo,hi):
                    r=run_one(e,v,args.slot,j,mode)
                    if not writer:
                        writer=csv.DictWriter(fp,fieldnames=r.keys());writer.writeheader()
                    writer.writerow(r);fp.flush()
                    print(args.slot,mode,j,r['predicted'],r['success'],r['released_stable'],round(time.monotonic()-start,2),flush=True)
    finally:v.close();e.close()
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--slot',type=int,choices=[0,1,2],required=True)
    p.add_argument('--out',default='results')
    p.add_argument('--start',type=int,default=0)
    p.add_argument('--end',type=int,default=50)
    p.add_argument('--modes',nargs='+',choices=['native','thermal','rgb_fixed','mismatch'],default=['native','thermal','rgb_fixed','mismatch'])
    batch(p.parse_args())
