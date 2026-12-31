"""Full open-loop LIBERO demonstration compatibility and tactile coverage.

No policy uses these data. Screen all tasks and stratify the 15 declared tasks.
Run sensor tap only on the second replay of each action sequence. No asset edits.
"""
from pathlib import Path
from .source_traces import PLAN,series,entry,check,sha
from .bench import ROOT,make,init,mj
from .alignment import local_model
from .compatibility import StockViews
from .sense import Rig,NAMES
from .touch_grid import Observer,specification,NativeGrid
from .grid_build import load
from .surface_stream import SurfaceBuffer
from .wrench import GripperResultants
from .contact_surface import extract
from .tactile import statistics
import numpy as np,csv,contextlib,time,json,argparse,gc,hashlib
from collections import Counter
def state(m,d):
    spec=mj.mjtState.mjSTATE_INTEGRATION
    out=np.empty(mj.mj_stateSize(m,spec))
    mj.mj_getState(m,d,out,spec)
    return out
def setup(e,xml,initial,grip):
    # Reload the very same archived MJCF in both arms of the comparison.
    e.env.reset()
    e.reset_from_xml_string(xml)
    e.sim.reset()
    e.env.robots[0].gripper.current_action=np.zeros(1)
    e.set_init_state(initial.copy())
    e.env.robots[0].gripper.current_action=np.array([1.,-1.]) if grip<0 else np.array([-1.,1.])
    return e.sim.model._model,e.sim.data._data
def comparisons(q):
    m,d=q
    return dict(nsite=m.nsite,nbody=m.nbody,ngeom=m.ngeom,nsensor=m.nsensor,
        cam_pos=sha(m.cam_pos),cam_quat=sha(m.cam_quat),cam_fovy=sha(m.cam_fovy),bodies=sha(m.body_pos),
        geom_pos=sha(m.geom_pos),sizes=sha(m.geom_size),types=sha(m.geom_type),masses=sha(m.body_mass),
        geom_rgba=sha(m.geom_rgba),geom_friction=sha(m.geom_friction),kinematic=sha(np.r_[m.actuator_gainprm.ravel(),m.actuator_ctrlrange.ravel()]))
def drive(e,m,d,actions,after=None):
    states=[state(m,d)];returns=[]
    if after is not None:after(0)
    for j,a in enumerate(actions,1):
        _,r,t,_=e.step(a)
        returns.append((float(r),int(t)));states.append(state(m,d))
        if after is not None:after(j)
    assert bool(e.check_success())==bool(returns[-1][1])
    return np.stack(states),np.array(returns)
class Tap:
    def __init__(self,grid,save):
        self.buffer=SurfaceBuffer(grid.m)
        self.wrench=GripperResultants(grid.m);self.sensed=[];self.wrench_error=[];self.outside=[]
        self.grids=[];self.direct=[];self.counts=[];self.coverage=[];self.widths=[]
        self.kinds=Counter();self.direct_types=Counter();self.gaps=Counter()
        self.save=save;self.depths=[];self.sumerrors=[];self.agg=[]
        self.grid=grid;self.details=[]
    def __call__(self,tick,g,x):
        hand,ext,engine=self.wrench.measure(g.m,g.d,diagnostic=True)
        self.wrench_error.append(abs(hand-engine).max(0))
        self.wrench.add(tick,hand);self.sensed.append(hand);self.outside.append(ext)
        ps=extract(g.m,g.d,self.buffer.ids)
        self.buffer.record(tick,ps)
        _,pred,field=self.buffer.data[-1]
        ok=self.buffer.support[-1][1]
        q=self.buffer.subgrid[-1][1]
        assert tick==len(self.counts)*5
        f=np.zeros((2,3));cnt=np.zeros((2,4),dtype=np.int32)
        bodies=g.m.geom_bodyid
        for p in ps:
            k=p['side'];f[k]+=p['load']
            if np.max(abs(p['load']))<=1e-6:continue
            self.kinds[p['kind']]+=1
            cnt[k,int(not p['self_contact'])]+=1
            if not ok[k]:self.gaps[p['kind']]+=1
            if self.save:self.details.append((tick//5,k,p))
        # For diagnostics only, account for external contacts of a fingertip
        # outside the inner pad (e.g., a push from the finger knuckle).
        for c in g.d.contact:
            if c.efc_address<0 or min(c.geom1,c.geom2)<0:continue
            for geom,other in ((c.geom1,c.geom2),(c.geom2,c.geom1)):
                if geom in self.buffer.ids:continue
                own=g.m.body(bodies[geom]).name;name=g.m.body(bodies[other]).name
                if not own.startswith('gripper') or name.startswith(('gripper','robot')):continue
                self.direct_types[own]+=1
                k=int(('right' in own) or ('joint2' in own))
                cnt[k,2]+=1
        for k in range(2):
            cnt[k,3]=np.count_nonzero(field[k]>0)
            if ok[k]:self.sumerrors.append(float(abs(pred[k].sum((0,1),dtype=float)-f[k]).max()))
        self.counts.append(cnt);self.direct.append(f)
        self.grids.append(x.astype('<f4'))
        self.agg.append(pred.sum((1,2),dtype=float));self.coverage.append(ok);self.widths.append(q)
        if self.save:self.depths.append(field)
    def summarize(self):
        cnt=np.stack(self.counts);valid=np.stack(self.coverage)
        ext=cnt[...,1]>0;selfc=cnt[...,0]>0;finger=cnt[...,2]>0
        grid=np.stack(self.grids)
        bins=np.count_nonzero(np.any(grid!=0,axis=-1),axis=(2,3))
        force=np.stack(self.direct)
        qualified=ext&valid
        err=abs(grid.sum((2,3),dtype=float)-force)
        data=dict(frames=len(cnt),external_pad=int(ext.sum()),self_pad=int(selfc.sum()),
            external_times=int(ext.any(1).sum()),bilateral_times=int(ext.all(1).sum()),
            other_gripper_times=int(finger.any(1).sum()),
            active_grid_times=int((bins>0).any(1).sum()),pad_times=int((ext|selfc).any(1).sum()),
            occupied_ext=int((ext&(cnt[...,3]>0)).sum()),covered_ext=int(qualified.sum()),
            empty_ext=int((ext&(cnt[...,3]==0)).sum()),missing_total=int((~valid).sum()),
            multi_ext=int((cnt[...,1]>1).sum()),refined=int((np.array(self.widths)>32).sum()),
            peak_normal_ext_N=float(force[ext,2].max()) if ext.any() else None,
            median_ext_cells=float(np.median(cnt[ext,3])) if ext.any() else None,
            median_ext_bins=float(np.median(bins[ext])) if ext.any() else None,
            load_error_valid_N=max(self.sumerrors,default=0.),grid_minus_pad_N=float(err.max()),
            primitives=dict(self.kinds),uncovered_types=dict(self.gaps))
        arrays=dict(time=np.arange(len(cnt))*.01,counts=cnt,force_N=force,grid_sum_N=grid.sum((2,3),dtype=float),
                  patch_sum_N=np.stack(self.agg),covered=valid,width=np.array(self.widths,dtype='u2'),bins=bins)
        outside=np.stack(self.outside)
        active=np.linalg.norm(outside[...,:3],axis=-1)>1e-6
        impacted=active.any(1);gaps=impacted&~ext.any(1)
        difference=np.max(np.stack(self.wrench_error),axis=0)
        data.update(hand_external_times=int(impacted.sum()),nonpad_only_times=int(gaps.sum()),
            hand_ext_peak_N=float(np.linalg.norm(outside[...,:3],axis=-1).max()),
            finger_external_times=int(active[:,:2].any(1).sum()),palm_external_times=int(active[:,2].sum()),
            wrench_mismatch_N=float(difference[:3].max()),wrench_mismatch_Nm=float(difference[3:].max()))
        arrays.update(wrench=np.stack(self.sensed).astype('f'),wrench_external=outside.astype('f'),wrench_error=difference)
        if self.save:arrays.update(grid=grid,depth_m=np.stack(self.depths))
        return data,arrays
def pair_once(e,row,demo,directory,dst,record_clip=False):
    code=row['code'];key=entry(row,demo)
    p=directory/(key+'.npz');meta=check(p,row,demo)
    with np.load(p) as z:
        a=z['actions'];initial=z['initial'];xml=local_model(str(z['xml']))
    assert hashlib.sha256((ROOT/'bddl_files'/row['suite']/(row['task']+'.bddl')).read_bytes()).hexdigest()==row['bddl_sha']
    assert meta['source_action_sha']==sha(a)
    m,d=setup(e,xml,initial,a[0,-1]);preview=comparisons((m,d))
    reference,y=drive(e,m,d,a)
    # Changing assets or generating a fresh XML would silently change fixtures.
    instrumented=specification(e,16,source_xml=xml)
    m,d=setup(e,instrumented,initial,a[0,-1])
    old=preview;after=comparisons((m,d))
    assert all(old[k]+(2 if k in ('nsite','nsensor') else 0)==after[k] if type(old[k])==int else old[k]==after[k] for k in old)
    grid=NativeGrid(m,d,16);tap=Tap(grid,record_clip)
    probes=[];snapshots=[];frames=[];timing=[]
    ask=set(np.rint(np.linspace(0,len(a),6)).astype(int))
    first=False
    with contextlib.ExitStack() as stack:
        ob=stack.enter_context(Observer(e,grid,tap))
        view=StockViews(m,d,128,128);stack.callback(view.close)
        rig=stack.enter_context(Rig(e,seed=701+int(row['index']),views=view))
        def probe(i):
            nonlocal first
            if record_clip:
                # Source cameras are untouched. Each camera image starts at the
                # same motion boundary as the force and surface sample.
                frames.append(np.hstack([view.read('look_left'),view.read('look_wrist')]))
            first_this=bool(not first and np.any(np.array(tap.counts[-5:])[:,:,1]))
            if first_this:first=True
            if i not in ask and not first_this:return
            rec=rig.packet(NAMES);rec['feel_contact']=ob.window.packet(rig.t,format='map')
            fac=tap.buffer.packet(rig.t,format='raw')
            assert all(np.all(np.isfinite(x['value'])) and x['age_s']>=0 for x in [*rec.values(),fac])
            assert all(np.array_equal(rec[k]['value'].shape,(128,128,3)) for k in NAMES[:3])
            assert rec['listen']['value'].shape==(12000,) and rec['sense_heat']['value'].shape==(24,32)
            assert rec['measure_depth']['value'].shape==(128,128) and rec['feel_contact']['value'].shape==(2,16,16,3)
            assert np.array_equal(fac['value'],tap.buffer.data[-1][2])
            assert np.array_equal(rec['feel_contact']['value'],tap.grids[-1])
            assert np.array_equal(tap.wrench.packet(rig.t,format='raw')['value'],tap.sensed[-1].astype('f'))
            probes.append([i,int(first_this),int(np.count_nonzero(rec['measure_depth']['value'])),int(np.abs(rec['listen']['value'].astype('i4')).max())])
            if record_clip:
                snapshots.append({k:r['value'] for k,r in rec.items()});timing.append([x['t_s'] for x in rec.values()])
        actual,w=drive(e,m,d,a,probe)
        assert ob.tick==rig.tick==len(a)*25
    stats,archive=tap.summarize()
    assert stats['frames']==1+5*len(a)
    assert reference.shape==actual.shape
    assert np.isfinite(actual).all() and np.isfinite(reference).all()
    delta=abs(reference-actual)
    data=dict(index=row['index'],suite=row['suite'],task=row['task'],code=code,demo=demo,
             action_sha=meta['source_action_sha'],actions=len(a),grip=float(a[0,-1]),state_width=reference.shape[1],
             reference_sha=sha(reference),observed_sha=sha(actual),max_delta=float(delta.max()),
             changed_steps=int(np.any(delta>0,axis=1).sum()),return_equal=int(np.array_equal(y,w)),
             terminal=int(y[-1,1]),ever=int(y[:,1].max()),tapped_terminal=int(w[-1,1]),
             probes=len(probes),channels=len(NAMES),thermal='ambient and robot only, no object temperature labels',**stats)
    archive.update(state_max_delta=delta.max(1),ref_rewards_done=y,paired_rewards_done=w,
                   probes=np.array(probes))
    if record_clip:
        archive.update(rgb_pair=np.stack(frames),sensed_at=np.array(timing))
        archive.update({'check_'+k:np.stack([x[k] for x in snapshots]) for k in NAMES})
        trace=dst/'geometry';trace.mkdir(exist_ok=True,parents=True)
        if tap.details:
            rec={k:np.stack([p[k] for t,s,p in tap.details]) for k in ['kind','radius','rel_p','rel_R','load','self_contact']}
            np.savez_compressed(trace/(code+'.npz'),step=[t for t,s,p in tap.details],side=[s for t,s,p in tap.details],**rec)
    temp=dst/(key+'.tmp.npz')
    np.savez_compressed(temp,**archive);temp.replace(dst/(key+'.npz'))
    temp=dst/(key+'.tmp.json')
    temp.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n');temp.replace(dst/(key+'.json'))
    return data
def process(opt):
    load();init()
    rows=PLAN['inventory']
    if opt.jobs:
        keys=set(opt.jobs);rows=[r for r in rows if str(r['index']) in keys or r['code'] in keys]
    rows=sorted(rows,key=lambda r:(not r['code'],r['index']))
    assert 0<=opt.slot<opt.workers
    rows=rows[opt.slot::opt.workers];dst=Path(opt.out)/'runs';src=Path(opt.inputs)
    dst.mkdir(exist_ok=True,parents=True)
    origin=time.perf_counter()
    for row in rows:
        if opt.available and not (src/('task_%03d.json'%row['index'])).exists():continue
        e=None
        try:
            for demo in series(row):
                if opt.first and demo!=0:continue
                saved=dst/(entry(row,demo)+'.json')
                if saved.exists():
                    assert saved.with_suffix('.npz').is_file();continue
                if e is None:e=make(row['task'],row['suite'])
                data=pair_once(e,row,demo,src,dst,bool(row['code']) and demo==0)
                print(data['index'],data['code'],demo,round(time.perf_counter()-origin,2),data['max_delta'],data['return_equal'],
                    data['external_pad'],data['covered_ext'],data['empty_ext'],data['primitives'],data['terminal'],flush=True)
        finally:
            if e is not None:e.close()
        gc.collect()
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--inputs',default='reference/stock_contact/traces');p.add_argument('--out',default='runs/stock_contact')
    p.add_argument('--jobs',nargs='+');p.add_argument('--workers',type=int,default=1);p.add_argument('--slot',type=int,default=0)
    p.add_argument('--first',action='store_true');p.add_argument('--available',action='store_true')
    process(p.parse_args())
