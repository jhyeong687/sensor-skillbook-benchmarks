"""Read-only provenance and alignment audit for the official front-bowl HDF5.
Never assumes row i of the archived observations corresponds to states[i].
"""
from __future__ import annotations
from .dataset import digest,SHA,URL
from .bench import ROOT,states,BOWLS,make,mj
from .rollouts import sha
from .compatibility import StockViews
import numpy as np
from pathlib import Path
import h5py,json,csv,xml.etree.ElementTree as ET
def check_file(source):
    if digest(source)!=SHA:raise ValueError('Requires the pinned original HDF5. See kit.dataset.')
def inspect(source,out):
    check_file(source)
    path=Path(out);path.mkdir(exist_ok=True,parents=True)
    results=[]
    saved=states(BOWLS[0])
    with h5py.File(source,'r') as f:
        data=f['data']
        for key in sorted(data,key=lambda s:int(s.split('_')[-1])):
            ep=data[key]
            obs=ep['obs'];ss=ep['states'][:];a=ep['actions'][:]
            arm=obs['joint_states'][:];finger=obs['gripper_states'][:]
            dims=tuple(ss.shape)
            if arm.shape[1]!=7 or a.shape[1]!=7 or finger.shape[1]!=2:raise RuntimeError('Schema drift')
            if not results:
                meta=dict(file_sha=SHA,url=URL,attributes=list(data.attrs),demos=len(data),
                          first_arrays={k:{'shape':v.shape,'dtype':str(v.dtype)} for k,v in [*obs.items(),*[(n,ep[n]) for n in ('actions','states','robot_states','rewards','dones')]]},
                          episode_attributes=list(ep.attrs),example=key)
                print('metadata',meta,flush=True)
            assert all(len(val)==len(a) for val in (ss,arm,finger,obs['agentview_rgb'],obs['eye_in_hand_rgb']))
            dt=np.diff(ss[:,0])
            row=dict(episode=key,n=len(a),state_dim=ss.shape[1],action_dim=a.shape[1],
                     dt=float(np.median(dt)),maxtime_error=float(abs(dt-.05).max()),
                     state_sha=sha(ss),action_sha=sha(a),closest_pruned=int(np.argmin(np.linalg.norm(saved-ss[0],axis=1))),
                     first_state_match=int(np.any(np.all(saved==ss[0],axis=1))))
            # Evaluate on identical interior rows for all offsets. Times are simulator seconds.
            for name,q,x in (('q',arm,ss[:,1:8]),('gap',finger,ss[:,8:10])):
                errs=[]
                for k in range(-2,3):
                    err=float(np.mean((q[2:-2]-x[2+k:len(q)-2+k])**2)**.5)
                    errs.append(err);row[f'{name}_s{k:+}']=err
                row[f'{name}_best']=int(np.argmin(errs))-2
            qobs=np.column_stack([arm,finger])
            row['interior_pairs']=len(ss)-1
            row['exact_pairs']=int((qobs[:-1]==ss[1:,1:10]).all(axis=1).sum())
            if row['exact_pairs']!=row['interior_pairs']:raise ValueError('State/observation mismatch')
            results.append(row)
    with open(path/'demo_alignment.csv','w',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=results[0]);w.writeheader();w.writerows(results)
    meta.update(frames=sum(r['n'] for r in results),matches=sum(r['first_state_match'] for r in results),
                unique_pruned=len(set(r['closest_pruned'] for r in results)))
    for name in ['exact_pairs','interior_pairs']:
        meta[name]=sum(r[name] for r in results)
    for k in ('q','gap'):
        meta[k+'_counts']={str(i):sum(r[k+'_best']==i for r in results) for i in range(-2,3)}
        meta[k+'_median_rmse']={str(i):float(np.median([r[f'{k}_s{i:+}'] for r in results])) for i in range(-2,3)}
    (path/'demo_inventory.json').write_text(json.dumps(meta,indent=2))
    print('results',meta['frames'],meta['matches'],meta['q_counts'],meta['gap_counts'],meta['q_median_rmse'],flush=True)
    return meta

def local_model(encoded):
    """Resolve only the known asset directories using the verified published file.
    XML path changes are in memory. No visual or physical parameters are changed.
    """
    import robosuite
    root=ET.fromstring(encoded)
    suite=Path(robosuite.__file__).resolve().parent
    for elem in root.iter():
        if elem.get('file') is None:continue
        path=Path(elem.get('file'))
        if elem.tag not in ('texture','mesh'):raise ValueError(elem.tag)
        if 'robosuite' in path.parts:base=suite;token='robosuite'
        elif 'libero' in path.parts:base=ROOT;token='libero'
        elif 'chiliocosm' in path.parts:base=ROOT;token='chiliocosm'
        else:raise ValueError(path.name)
        j=max(i for i,x in enumerate(path.parts) if x==token)
        fname=base.joinpath(*path.parts[j+1:]).resolve()
        if base not in fname.parents or not fname.is_file():raise FileNotFoundError(path.name)
        elem.set('file',str(fname))
    return ET.tostring(root,encoding='unicode')

def init_episode(e,episode):
    e.env.reset()
    e.reset_from_xml_string(local_model(episode.attrs['model_file']))
    e.sim.reset()
    e.env.robots[0].gripper.current_action=np.zeros(1)
    e.set_init_state(episode['states'][0])
    assert e.get_sim_state().shape==episode['states'][0].shape

def pixel_check(e,ep,sample=16):
    s=ep['states'][:];o=ep['obs']
    v=StockViews(e.sim.model._model,e.sim.data._data,128,128)
    out=[]
    try:
        for t in np.linspace(2,len(s)-3,sample,dtype=int):
            for shift in (-1,0,1,2):
                e.set_state(s[t+shift]);e.sim.forward()
                for n,k in [('look_left','agentview_rgb'),('look_wrist','eye_in_hand_rgb')]:
                    x=v.read(n)
                    archived=o[k][t].astype(float)
                    out.append(dict(index=int(t),camera=n,delta=shift,mae=float(abs(archived-x).mean()),
                                    mae_flip_y=float(abs(archived-x[::-1]).mean())))
    finally:v.close()
    return out
def check_pixels(source,out):
    check_file(source)
    e=make()
    try:
        with h5py.File(source,'r') as f:
            ep=f['data/demo_0']
            init_episode(e,ep)
            res=pixel_check(e,ep)
        with open(Path(out)/'demo_pixel_check.csv','w',newline='') as fp:
            w=csv.DictWriter(fp,fieldnames=res[0]);w.writeheader();w.writerows(res)
        for k in ['look_left','look_wrist']:
            for i in (-1,0,1,2):
                print(k,i,[round(np.mean([r[v] for r in res if r['camera']==k and r['delta']==i]),3) for v in ('mae','mae_flip_y')])
    finally:e.close()
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--file',default='data/front.hdf5');p.add_argument('--out',default='results')
    a=p.parse_args()
    inspect(a.file,a.out);check_pixels(a.file,a.out)
