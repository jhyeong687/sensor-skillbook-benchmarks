"""Five-suite compatibility check. No visual reskin, actuator change or new body.
One published initial state and a five-tick probe per task, not a task solve.
"""
from .bench import *
from .sense import Rig,NAMES
from .optics import Views
from .rollouts import sha
import csv,gc,time,traceback
from PIL import Image

class StockViews(Views):
    """The first and wrist RGB views use the stock camera names. Additional
    camera is a virtual viewer pose. Arrays here are in top-left display order.
    Stored demonstration images themselves always have priority for training.
    """
    depth_profile = 'LIBERO'
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw)
        # Match robosuite 1.4 _reset_internal. In particular keep the native
        # burner display when a task changes that site's alpha.
        self.stock=mj.MjvOption()
        self.stock.geomgroup[0]=0
        self.stock.geomgroup[1]=1
    def read(self,skill):
        if skill not in ('look_left','look_wrist'):
            # Extra oblique view and geometric depth omit all non-mesh sites.
            return super().read(skill)
        old=self.opt
        try:
            self.opt=self.stock
            return super().read('agentview' if skill=='look_left' else skill)
        finally:self.opt=old

def paired(e,state,with_sensors,tasks=None):
    e.env.robots[0].gripper.current_action=np.zeros(1)
    obs=reset(e,state)
    m,d=e.sim.model._model,e.sim.data._data
    full=mj.mjtState.mjSTATE_INTEGRATION
    def state_now():
        s=np.empty(mj.mj_stateSize(m,full))
        mj.mj_getState(m,d,s,full)
        return s
    path=[state_now()]
    done=[];rwd=[]
    v=rig=None
    read={}
    if with_sensors:
        v=StockViews(m,d,128,128)
        rig=Rig(e,values={},seed=42,views=v)
    try:
        for k in range(5):
            # Small free-space motions plus an open finger command.
            _,r,t,_=e.step(np.array([.02*(1-2*(k%2)),0.,.02,0.,0.,0.,-1.]))
            if with_sensors and k in (0,4):
                read=rig.packet(NAMES,window=False)
                assert len(read)==7 and all(np.isfinite(x['value']).all() for x in read.values())
                assert all(x['age_s']>=0 for x in read.values())
            path.append(state_now());rwd.append(float(r));done.append(int(t))
        if with_sensors:
            assert rig.tick==125 and read['sense_heat']['pages_s']==[.126,.25]
            assert read['feel_contact']['value'].shape==(2,77,3)
            assert read['measure_depth']['value'].shape==(128,128)
            assert read['listen']['value'].shape==(12000,)
            assert read['sense_heat']['value'].shape==(24,32)
            for name in NAMES[:3]:assert read[name]['value'].shape==(128,128,3)
            if tasks:Image.fromarray(read['look_left']['value']).save(tasks)
        return np.stack(path),rwd,done
    finally:
        if rig:rig.close()
        if v:v.close()

def check(suite,task,out):
    x=dict(suite=suite,task=task,pass_7=0,matched=0,initial_count=0,max_abs=None,return_equal=0,
           start_equal=0,initial_state='',trace_plain='',trace_tapped='',bddl_sha='',error='')
    e=None
    try:
        x['bddl_sha']=__import__('hashlib').sha256((ROOT/'bddl_files'/suite/(task+'.bddl')).read_bytes()).hexdigest()
        ss=states(task,suite)
        x['initial_count']=len(ss)
        e=make(task,suite)
        pre_m=e.sim.model._model
        cm=sha(pre_m.cam_pos)+sha(pre_m.cam_quat)+sha(pre_m.cam_fovy)
        a,ar,at=paired(e,ss[0],False)
        b,br,bt=paired(e,ss[0],True,out)
        assert cm==sha(pre_m.cam_pos)+sha(pre_m.cam_quat)+sha(pre_m.cam_fovy)
        x.update(pass_7=1,initial_state=sha(a[0]),start_equal=int(np.array_equal(a[0],b[0])),
                 trace_plain=sha(a),trace_tapped=sha(b),matched=int(np.array_equal(a,b)),
                 max_abs=float(np.max(abs(a-b))),return_equal=int(ar==br and at==bt))
    except Exception as exc:
        x['error']=f'{type(exc).__name__} {exc}'[:160]
        traceback.print_exc(limit=3)
    finally:
        if e:e.close()
        gc.collect()
    return x
def run(out='results',subset=None,limit=None):
    path=Path(out);(path/'stock').mkdir(parents=True,exist_ok=True)
    order=['libero_10','libero_spatial','libero_object','libero_goal','libero_90']
    begin=time.monotonic()
    with (path/'stock.csv').open('w',newline='') as fp:
        w=None
        for suite in subset or order:
            tasks=sorted((ROOT/'bddl_files'/suite).glob('*.bddl'))[:limit]
            for idx,bddl in enumerate(tasks):
                r=check(suite,bddl.stem,path/'stock'/f'{suite}_{idx:02}.png')
                if not w:w=csv.DictWriter(fp,fieldnames=r);w.writeheader()
                w.writerow(r);fp.flush()
                print(suite,idx,r['matched'],r['error'],round(time.monotonic()-begin,1),flush=True)
if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',default='results');ap.add_argument('--suite',nargs='+')
    ap.add_argument('--limit',type=int)
    args=ap.parse_args()
    run(args.out,args.suite,args.limit)
