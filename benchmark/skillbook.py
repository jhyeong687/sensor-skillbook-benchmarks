"""Sensor Skillbook Python client. Import, list_tasks and describe are simulation-free.

Use reset explicitly to create the selected environment. No policy, training,
automatic episode sweep or reward loop is launched by this module.
"""
from pathlib import Path
from kit.contracts import resolve as resolve_contract
import json, math, os, subprocess
root=Path(__file__).resolve().parent
def _read(f):return json.loads((root/f).read_text(encoding='utf-8'))
def list_tasks(selected=False):
    """Return the ordered LIBERO manifest. The stable key is (suite,task)."""
    return [r for r in _read('catalog.json') if not selected or r['code']]
def describe(task='O1',*,tactile='auto',mode='A',geometry='stock',fixed=None):
    """Return a copy of the specification. Task metadata is not an observation."""
    label=str(task)
    alias={'heat':'Heat','lab':'lab','m3l':'M3L'}
    group=alias.get(label.lower(),'LIBERO')
    spec=_read('benchmark.json')
    out={'version':spec['version'],'name':group,'profile':spec['profiles'][group],'channels':spec['sensor_schema']}
    tactile,selected=resolve_contract(spec,group,mode,geometry,tactile,fixed)
    out.update(mode=mode,geometry=geometry,fixed=list(selected),access=spec['access'])
    out['channels']['feel_contact']=spec['touch_formats'][tactile]
    if group=='LIBERO':
        choices=[r for r in list_tasks() if str(r['id'])==label or r['code']==label.upper() or r['task']==label]
        if len(choices)!=1:raise KeyError(task)
        out['task']=choices[0]
    return out
class Benchmark:
    """One selected environment, no simulation until reset. The policy consumes
    the returned observations. Keep this object and its constructor arguments host-side.
    """
    def __init__(self,task='O1',*,mode='A',geometry='stock',layout=None,demo=None,seed=None,goal=None,endpoint=None,output=None,tactile='auto',fixed=None):
        self.spec=describe(task,tactile=tactile,mode=mode,geometry=geometry,fixed=fixed)
        tactile=self.spec['channels']['feel_contact']['format']
        self.task=str(task)
        self.mode=mode
        if mode not in ('A','B','C','E'):raise ValueError('mode')
        if geometry not in self.spec['profile']['geometry']:raise ValueError('geometry')
        self.args=['bash',str(root/'benchmark.sh'),'open',self.task,'--mode',mode,'--geometry',geometry,'--tactile',tactile]
        if mode=='B':self.args+=['--fixed',','.join(self.spec['fixed'])]
        for k,v in dict(layout=layout,demo=demo,seed=seed,goal=goal,endpoint=endpoint).items():
            if v is not None:
                if type(v)!=int:raise ValueError(k)
                self.args+=['--'+k,str(v)]
        self.output=Path(output).resolve() if output is not None else root/'runs'
        self._p=None;self._finished=False;self.record=None;self.used=0
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def reset(self):
        """Start one new session only on an explicit request. Never sends a task action."""
        import tempfile
        self.close()
        self.output.mkdir(parents=True,exist_ok=True)
        self.record=Path(tempfile.mkdtemp(prefix='session-',dir=self.output))
        self._finished=False;self.used=0
        self._p=subprocess.Popen([*self.args,'--out',str(self.record)],cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf-8',bufsize=1)
        try:return self._request({'op':'begin'})
        except Exception:self.close();raise
    def _request(self,q):
        import numpy as np
        if self._p is None or self._finished:raise RuntimeError('No open episode. Call reset explicitly.')
        self._p.stdin.write(json.dumps(q,allow_nan=False)+'\n');self._p.stdin.flush()
        line=self._p.stdout.readline()
        if not line:raise RuntimeError('Simulator exited. Check the terminal and run setup if needed.')
        reply=json.loads(line)
        if 'error' in reply:raise ValueError(reply['error'])
        t=reply['simulation_s'];packet={}
        if 'file' in reply:
            target=Path(reply['file'])
            if target.name!=str(target) or target.suffix!='.npz':raise ValueError('Unexpected observation file')
            with np.load(self.record/target,allow_pickle=False) as a:packet={k:a[k] for k in a.files}
        if set(reply['sensors'])!=set(packet):raise ValueError('Incomplete packet')
        for name,x in packet.items():
            data=reply['sensors'][name];contract=self.spec['channels'][name]
            if name=='feel_contact' and (data.get('format')!=contract['format'] or data.get('units')!=contract['unit']):
                raise ValueError('Tactile unit or representation mismatch')
            if data['t_s']>t+1e-7 or data['age_s']<0 or abs(data['age_s']+data['t_s']-t)>1e-6:
                raise ValueError('Observation clock')
            if name=='feel_contact':
                if data.get('select')!=contract['selector'] or data.get('sample_times_s')!=[data['t_s']]:
                    raise ValueError('Tactile sample identity')
                if contract['format']=='optical':
                    mask=data.get('valid')
                    if not isinstance(mask,list) or len(mask)!=2 or not all(type(v) is bool for v in mask):
                        raise ValueError('Missing optical validity')
                    if np.any(x[~np.asarray(mask)]):raise ValueError('Invalid optical payload')
                if contract['selector']=='trailing_joint_medoid':
                    if abs(data['window_end_s']-t)>1.e-6 or data['age_s']>.040001 or data['local_window_samples']!=(1 if t==0 else 5):
                        raise ValueError('Invalid force window')
                elif data['age_s']>1.e-6:raise ValueError('Stale tactile sample')
            expected=contract['shape']
            if isinstance(expected,str):
                expected=self.spec['profile']['rgb_shapes'][name] if name.startswith('look_') else self.spec['profile']['depth_shape']
            if x.dtype!=np.dtype(contract['dtype']) or list(x.shape)!=expected or list(x.shape)!=data['shape']:
                raise ValueError('Unexpected type or shape for '+name)
            if not np.isfinite(x).all():raise ValueError('Non-finite sensor value')
        if self.mode=='A' and q['op'] in ('begin','move') and set(packet)!=set(self.spec['channels']):
            raise ValueError('Missing sensor in all-channel mode')
        if self.mode=='B' and q['op'] in ('begin','move') and set(packet)!=set(self.spec['fixed']):
            raise ValueError('Unexpected channels in fixed mode')
        if self.mode in ('C','E'):
            expected={q['name']} if q['op']=='observe' else set(q.get('observe_after',()))
            if set(packet)!=expected:raise ValueError('Unexpected requested channels')
        data={'proprio':reply['proprio'],**packet}
        if 'instruction' in reply:data['instruction']=reply['instruction']
        meta={k:v for k,v in reply.items() if k in ('id','simulation_s','sensors','raw_bytes','terminated','success','steps','command')}
        return data,meta
    def step(self,action,*,observe_after=()):
        """Issue one normalized native action row. No reward or hidden task state."""
        a=[float(v) for v in action]
        if len(a)!=len(self.spec['profile']['actions']) or not all(math.isfinite(v) and abs(v)<=1 for v in a):raise ValueError('Invalid action row')
        if self.remaining<=0:raise RuntimeError('No remaining actions. Finish or give up.')
        q={'op':'move','actions':[a]}
        if observe_after:
            if self.mode!='E' or isinstance(observe_after,str) or not set(observe_after)<=set(self.spec['channels']):raise ValueError('Invalid observe_after')
            q['observe_after']=list(observe_after)
        data,meta=self._request(q);self.used+=1;meta['remaining']=self.remaining
        return data,meta
    @property
    def remaining(self):return self.spec['profile']['max_steps']-self.used
    def observe(self,name,*,move_id=None):
        if self.mode not in ('C','E') or name not in self.spec['channels']:raise ValueError('Select C or E and a declared channel')
        q={'op':'observe','name':name}
        if move_id is not None:raise ValueError('v3 only exposes the current interval')
        return self._request(q)
    def finish(self,estimate=None,*,give_up=False):
        q={'op':'give_up' if give_up else 'finish'}
        if estimate is not None:
            if type(estimate)!=int:raise ValueError('estimate')
            q['estimate']=estimate
        _,meta=self._request(q);self._finished=True;self.close()
        return meta
    def close(self):
        p=self._p;self._p=None
        if p is None:return
        try:
            if p.stdin:p.stdin.close()
            try:p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.terminate()
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:p.kill();p.wait()
        finally:
            if p.stdout:p.stdout.close()
