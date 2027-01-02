"""Sensor Skillbook Python client. Import, list_tasks and describe are simulation-free.

Use reset explicitly to create the selected environment. No policy, training,
automatic episode sweep or reward loop is launched by this module.
"""
from pathlib import Path
from kit.contracts import spec as read_spec, resolve as resolve_contract, geometry_for, touch_schema, profile_for
import json, math, os, subprocess
root=Path(__file__).resolve().parent
def _read(f):return json.loads((root/f).read_text(encoding='utf-8'))
def list_tasks(selected=False):
    """Return the ordered LIBERO manifest. The stable key is (suite,task)."""
    return [r for r in _read('catalog.json') if not selected or r['code']]
def describe(task='O1',*,tactile='auto',mode='A',geometry='auto',fixed=None,resolution=None):
    """Return a copy of the specification. Task metadata is not an observation."""
    label=str(task)
    alias={'heat':'Heat','lab':'lab','m3l':'M3L'}
    group=alias.get(label.lower(),'LIBERO')
    spec=read_spec()
    out={'version':spec['version'],'name':group,'profile':profile_for(spec,group,resolution),'channels':spec['sensor_schema']}
    geometry=geometry_for(spec,group,geometry)
    tactile,selected=resolve_contract(spec,group,mode,geometry,tactile,fixed)
    out.update(mode=mode,geometry=geometry,fixed=list(selected),access=spec['access'])
    out['channels']['feel_contact']=touch_schema(spec,group)
    if group=='LIBERO':
        choices=[r for r in list_tasks() if str(r['id'])==label or r['code']==label.upper() or r['task']==label]
        if len(choices)!=1:raise KeyError(task)
        out['task']=choices[0]
    return out
class Benchmark:
    """One selected environment, no simulation until reset. The policy consumes
    the returned observations. Keep this object and its constructor arguments host-side.
    """
    def __init__(self,task='O1',*,mode='A',geometry='auto',layout=None,demo=None,seed=None,goal=None,endpoint=None,output=None,tactile='auto',fixed=None,resolution=None):
        self.spec=describe(task,tactile=tactile,mode=mode,geometry=geometry,fixed=fixed,resolution=resolution)
        geometry=self.spec['geometry']
        tactile=self.spec['channels']['feel_contact']['format']
        self.task=str(task)
        self.mode=mode
        if mode not in ('A','B','C','E'):raise ValueError('mode')
        if geometry not in self.spec['profile']['geometry']:raise ValueError('geometry')
        self.args=['bash',str(root/'benchmark.sh'),'open',self.task,'--mode',mode,'--geometry',geometry,'--tactile',tactile]
        if self.spec['name']=='LIBERO':self.args+=['--resolution',str(self.spec['profile']['resolution'])]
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
        if not math.isfinite(t) or t<0:raise ValueError('Invalid simulation time')
        if q['op']=='begin' and (reply.get('contract')!=self.spec['version'] or reply.get('geometry')!=self.spec['geometry'] or t!=0):
            raise ValueError('Runner configuration does not match the requested benchmark')
        if q['op']=='begin' and self.spec['name']!='M3L' and reply.get('depth_range_mm')!=self.spec['profile']['depth_mm']:
            raise ValueError('Wrist depth range does not match the requested benchmark')
        if q['op']=='begin' and self.spec['name']=='LIBERO' and reply.get('resolution')!=self.spec['profile']['resolution']:
            raise ValueError('Camera resolution does not match the requested benchmark')
        if (q['op']=='begin' and self.spec['name'] in ('Heat','lab') and
                reply.get('depth_method') != self.spec['profile']['depth_method']):
            raise ValueError('Wrist depth method does not match the requested benchmark')
        if 'file' in reply:
            target=Path(reply['file'])
            if target.name!=str(target) or target.suffix!='.npz':raise ValueError('Unexpected observation file')
            with np.load(self.record/target,allow_pickle=False) as a:packet={k:a[k] for k in a.files}
        if set(reply['sensors'])!=set(packet):raise ValueError('Incomplete packet')
        if reply.get('raw_bytes')!=sum(x.nbytes for x in packet.values()):raise ValueError('Sensor byte count mismatch')
        for name,x in packet.items():
            data=reply['sensors'][name];contract=self.spec['channels'][name]
            if name=='feel_contact' and (data.get('format')!=contract['format'] or data.get('units')!=contract['unit']):
                raise ValueError('Tactile unit or representation mismatch')
            if data['t_s']>t+1e-7 or data['age_s']<0 or abs(data['age_s']+data['t_s']-t)>1e-6:
                raise ValueError('Observation clock')
            expected=contract['shape']
            if name=='feel_contact':
                rate=contract['acquisition_hz']
                end=round(t*rate)
                if end==0:expected=contract['reset_shape']
                times=[i/rate for i in range(end-expected[0]+1,end+1)]
                if (end%contract['shape'][0] or abs(t-end/rate)>1e-8 or
                        data.get('select')!=contract['selector'] or data.get('sample_times_s')!=times or
                        data.get('rate_hz')!=rate or data.get('reset') is not (end==0) or
                        data.get('fields')!=contract['components'] or data.get('sides')!=contract['side_order'] or
                        data['t_s']!=times[-1] or data['age_s']>1.e-8):
                    raise ValueError('Tactile interval, order or clock mismatch')
            if isinstance(expected,str):
                expected=self.spec['profile']['rgb_shapes'][name] if name.startswith('look_') else self.spec['profile']['depth_shape']
            if x.dtype!=np.dtype(contract['dtype']) or list(x.shape)!=expected or list(x.shape)!=data['shape']:
                raise ValueError('Unexpected type or shape for '+name)
            if not np.isfinite(x).all():raise ValueError('Non-finite sensor value')
            if name=='measure_depth':
                lo,hi=self.spec['profile']['depth_mm']
                if np.any(((x>0)&(x<lo))|(x>hi)):
                    raise ValueError('Unexpected depth outside the fixed profile range')
        if self.mode=='A' and q['op'] in ('begin','move') and set(packet)!=set(self.spec['channels']):
            raise ValueError('Missing sensor in all-channel mode')
        if self.mode=='B' and q['op'] in ('begin','move') and set(packet)!=set(self.spec['fixed']):
            raise ValueError('Unexpected channels in fixed mode')
        if self.mode in ('C','E'):
            expected={q['name']} if q['op']=='observe' else set(q.get('observe_after',()))
            if set(packet)!=expected:raise ValueError('Unexpected requested channels')
        data={'proprio':reply['proprio'],**packet}
        if 'instruction' in reply:data['instruction']=reply['instruction']
        meta={k:v for k,v in reply.items() if k in ('id','simulation_s','sensors','raw_bytes','terminated','success','steps','command','depth_range_mm','depth_method','resolution')}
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
        if move_id is not None:raise ValueError('The benchmark only exposes the current interval')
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
