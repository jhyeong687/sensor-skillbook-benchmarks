"""Portable replay entry point, including the documented Scene 4 archival alias.
The pinned upstream files and the public XML remain unchanged.
"""
from .source_traces import PLAN,entry,series,sha,check
from .bench import LOCAL,ROOT,make,init
from .stock_contact import load,pair_once
from pathlib import Path
from contextlib import contextmanager
import numpy as np, argparse, json, tempfile,gc,sys
ARCHIVE_NAMES=(100,101,103,104)
def spec(row):
    path=ROOT/'bddl_files'/row['suite']/(row['task']+'.bddl')
    txt=path.read_text()
    assert sha(txt)==row['bddl_sha']
    if row['index'] in ARCHIVE_NAMES:
        assert row['task'].startswith('LIVING_ROOM_SCENE4_')
        assert txt.count('new_salad_dressing')==3
        assert 'new_salad_dressing' not in txt.split('(:goal')[-1]
        copy=txt.replace('new_salad_dressing','salad_dressing')
        assert txt.split('(:goal')[-1]==copy.split('(:goal')[-1]
        return copy
    return txt
@contextmanager
def environment(row,trace):
    with tempfile.TemporaryDirectory(dir=LOCAL) as scratch:
        if row['index'] in ARCHIVE_NAMES:
            with np.load(trace) as f:x=str(f['xml'])
            assert 'name="salad_dressing_1_main"' in x and 'name="new_salad_dressing_1_main"' not in x
            tmp=Path(scratch)/(row['task']+'.bddl');tmp.write_text(spec(row))
            e=make(row['task'],row['suite'],bddl_file_name=str(tmp))
        else:e=make(row['task'],row['suite'])
        try:yield e
        finally:e.close()
def lookup(code):
    if not str(code).strip():raise ValueError('Expected task code or zero-based local index')
    matches=[r for r in PLAN['inventory'] if str(r['index'])==str(code) or r['code']==str(code).upper()]
    if len(matches)!=1:raise ValueError('Unknown task '+str(code))
    return matches[0]
def run(a):
    rows=PLAN['inventory'] if not a.jobs else [lookup(code) for code in a.jobs]
    rows=sorted(rows,key=lambda r:(not r['code'],r['index']))
    assert 0<=a.slot<a.workers
    src=a.inputs;out=a.out/'runs';out.mkdir(exist_ok=True,parents=True)
    load();init()
    for r in rows[a.slot::a.workers]:
        ids=series(r) if a.demo is None else [a.demo]
        if not set(ids)<=set(series(r)):raise ValueError('Unavailable episode, see kit/task_suite.json')
        todo=[d for d in ids if not (out/(entry(r,d)+'.json')).exists()]
        if not todo:continue
        with environment(r,src/(entry(r,todo[0])+'.npz')) as e:
            for d in todo:
                key=entry(r,d)
                data=pair_once(e,r,d,src,out,bool(r['code']) and d==0)
                assert data['reference_sha']==data['observed_sha'] and data['return_equal']
                print(key,r['code'],'commands',data['actions'],'identical',data['max_delta']==0,'pad',data['external_pad'],'covered',data['covered_ext'],'final',data['terminal'],flush=True)
                if a.compare:
                    old=json.loads((a.compare/(key+'.json')).read_text())
                    assert data['action_sha']==old['action_sha']
                    with np.load(a.compare/(key+'.npz')) as x,np.load(out/(key+'.npz')) as y:
                        metrics=['counts','time','covered','width','wrench','bins','ref_rewards_done','force_N','patch_sum_N','grid_sum_N']
                        if 'depth_m' in x:metrics+=['grid','depth_m']
                        comp={k:bool(np.array_equal(x[k],y[k])) for k in metrics}
                    result=dict(same_archived_integrator=data['reference_sha']==old['reference_sha'],exact=comp)
                    (a.out/(key+'.check.json')).write_text(json.dumps(result,indent=1)+'\n')
                    print('Archived build comparison',result,flush=True)
        gc.collect()
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--inputs',type=Path,default=Path('reference/stock_contact/traces'));p.add_argument('--out',type=Path,required=True)
    p.add_argument('--jobs',nargs='+');p.add_argument('--demo',type=int)
    p.add_argument('--workers',type=int,default=1);p.add_argument('--slot',type=int,default=0)
    p.add_argument('--compare',type=Path)
    run(p.parse_args())
