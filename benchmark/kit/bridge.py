"""Local one-episode JSONL policy interface with raw NumPy sensor packets.
No network/API account is required. Servo action chunks are 20 Hz × 7 floats.
All public methods return observations, never complete LIBERO observations.
Use a trusted runner for isolation; this is an IO convention, not a sandbox.
"""
from .bench import make,BOWLS,states,reset
from .policy import proprio,control,R
from .messages import parse_alias,attach_data,stdio
from .touch_grid import attach,Observer
from .surface_stream import SurfaceBuffer
from .local_contact import PadForces,record
from .pad_plane import PadPlane,choose
from .wrench import GripperResultants
from .pad_window import PhysicalPads, PadWindow
from .contact_mount import attach_mounted, MountedObserver, prepare_mounted
from .contracts import resolve,spec,enforce,profile_for,LIBERO_RESOLUTIONS
from .lab import build,start
from .lab.camera import LabViews
from .lab.plant import LabRig
from .sense import Rig,NAMES
from .compatibility import StockViews
from .optics import Views
from .config import RIG
from .scenes import surfaces,conditions
from .rollouts import sha
from pathlib import Path
from collections import deque
import numpy as np,json,sys,contextlib,argparse

class Episode:
    def __init__(self,domain='lab',protocol='E',seed=321,goal=0,endpoint=4,layout=0,suite='libero_90',task=None,directory=None,touch_backend='grid16',touch_format='map',code=None,demo=None,view_b='front',near_mm=None,geometry='stock',contract=False,fixed=None,resolution=None):
        if domain not in ('lab','stock','bowls') or protocol not in 'ABCE' or len(protocol)!=1:raise ValueError('invalid profile')
        if geometry not in ('stock','fitted','compliant'):raise ValueError('geometry')
        if geometry=='compliant' and not contract:raise ValueError('Compliant requires the benchmark contract')
        self.geometry=geometry
        install=attach
        if geometry=='fitted':
            if touch_backend in ('pads77','surface32') or touch_format in ('imprint','load32'):
                raise ValueError('Use a grid backend with skillbook77 or pad_grid for fitted geometry. Analytic imprints do not support meshes.')
            from .fitted_geometry import attach_fitted as install,fitted
        self.domain=domain;self.protocol=protocol;self.logs=[];self.actions=[];self.finished=False
        self.fixed=('look_left','sense_heat','feel_contact','listen')
        self.contract=contract
        observer_type=Observer
        if contract:
            from functools import partial
            install=partial(attach_mounted,geometry=geometry)
            observer_type=MountedObserver
        self.pinned=fixed is not None
        self.tactile_window=PadWindow(archive=directory is not None) if contract else None
        group={'stock':'LIBERO','bowls':'Heat','lab':'lab'}[domain]
        config=spec()
        profile=profile_for(config,group,resolution)
        self.resolution=profile.get('resolution')
        default_near,self.far_mm=RIG['benchmark_profiles'][group]['depth_mm']
        if near_mm is None:near_mm=default_near
        if contract:
            if [near_mm,self.far_mm]!=profile['depth_mm']:
                raise ValueError('The benchmark locks the wrist depth range')
            touch_format,chosen=resolve(config,group,protocol,geometry,touch_format,fixed)
            if protocol=='B':self.fixed=chosen
            self.view_sources=profile['camera_channels']
            if domain=='stock' and view_b!='high_left':
                raise ValueError('The benchmark locks the stock side view')
            if touch_backend!='grid16':raise ValueError('Unexpected acquisition backend')
        elif fixed is not None:raise ValueError('Use --fixed with --contract')
        self.keep=deque(maxlen=8)
        self.pad_plane=None;self.surface=None;self.wrench=None;self.pad_force=None;self._stock_context=None
        if view_b!='front' and domain!='stock':raise ValueError('view_b is for stock LIBERO')
        if view_b not in ('front','high_left') or near_mm not in (default_near,195):raise ValueError('unknown rig')
        self.view_b=view_b;self.near_mm=near_mm
        if (code is not None or demo is not None) and domain!='stock':raise ValueError('code and demo are for stock LIBERO')
        if demo is not None and not code:raise ValueError('Use a panel code or local manifest index with --demo')
        if touch_backend not in ('pads77','grid8','grid16','grid32','surface32'):raise ValueError('Unknown tactile sensor')
        if touch_backend=='pads77' and touch_format!='map':raise ValueError('pads77 uses only map. Use a grid backend for summary or raw.')
        self.backend=touch_backend;self.touch_format=touch_format;self.observer=None;self.touch_opts={}
        if touch_format not in ('link_force','optical','map','summary','raw','wrench','imprint','load32','pad_force','pad_grid','skillbook77'):raise ValueError('Unknown tactile format')
        self.directory=None if directory is None else Path(directory)
        if self.directory:
            self.directory.mkdir(exist_ok=True,parents=True)
            if any(self.directory.iterdir()):raise FileExistsError('Choose an empty episode directory')
        if domain=='lab':
            if endpoint not in (2,3,4,5) or goal not in (0,1):raise ValueError('lab parameters')
            self.e=build(goal,seed)
            g=None if touch_backend=='pads77' else install(self.e,16 if touch_backend=='surface32' else int(touch_backend[4:]),lab=True)
            self.p=proprio(start(self.e,seed))
            if g:self._set_observer(g,observer_type)
            self.v=LabViews(self.e.sim.model._model,self.e.sim.data._data,near_mm=near_mm)
            self.r=LabRig(self.e,seed,goal,endpoint,self.v,window=self.tactile_window if geometry=='compliant' else None)
            self.prompt='Dock the sample closest to 22 C. Find the last heating dose. Confirm with one more press. Report the last heating dose number.'
        else:
            if domain=='bowls':
                if goal not in (0,1,2):raise ValueError('bowls goal')
                task=BOWLS[goal];suite='libero_90';initial=BOWLS[0]
            else:
                if code is not None:
                    if task:raise ValueError('Use a code or a task name')
                    from .stock_panel import lookup,environment,entry,series,check,load
                    from .stock_contact import local_model,setup,specification,NativeGrid
                    row=lookup(code);task=row['task'];suite=row['suite']
                task=task or BOWLS[0];initial=task
            if '/' in task+suite or '..' in task+suite:raise ValueError('task')
            rig_seed=2570+layout
            if demo is None:
                self.e=make(task,suite)
                g=None if touch_backend=='pads77' else install(self.e,16 if touch_backend=='surface32' else int(touch_backend[4:]))
                self.p=proprio(reset(self.e,states(initial,suite)[layout]))
            else:
                if demo not in series(row):raise ValueError('Choose an available demonstration')
                trace=Path(__file__).resolve().parents[1]/'reference/stock_contact/traces'/(entry(row,demo)+'.npz')
                check(trace,row,demo)
                if not contract:load()
                self._stock_context=environment(row,trace)
                self.e=self._stock_context.__enter__()
                with np.load(trace) as z:
                    xml=local_model(str(z['xml']));archive_initial=z['initial'];grip=z['actions'][0,-1]
                if contract:
                    xml, verify_model = prepare_mounted(xml, geometry)
                else:
                    if geometry=='fitted':
                        from .fitted_geometry import assert_unchanged
                        import mujoco as mj
                        before=mj.MjModel.from_xml_string(xml)
                        xml,_=fitted(xml)
                    if touch_backend!='pads77':
                        width=16 if touch_backend=='surface32' else int(touch_backend[4:])
                        xml=specification(self.e,width,source_xml=xml)
                m,d=setup(self.e,xml,archive_initial,grip)
                if contract:
                    if verify_model is not None:verify_model(m)
                elif geometry=='fitted':assert_unchanged(before,m)
                if contract:
                    from types import SimpleNamespace
                    g=SimpleNamespace(m=m,d=d)
                else:g=None if touch_backend=='pads77' else NativeGrid(m,d,width)
                self.p=proprio(self.e.env._get_observations())
                rig_seed=701+row['index']
            if g:self._set_observer(g,observer_type)
            m,d=self.e.sim.model._model,self.e.sim.data._data
            if domain=='stock':
                from .mounted import MountedViews
                self.v=MountedViews.for_profile(m,d,profile,view=view_b,near_mm=near_mm);values={}
                import re
                from .bench import ROOT
                text=(ROOT/'bddl_files'/suite/(task+'.bddl')).read_text()
                mat=re.search(r'\(:language\s+([^)]*)\)',text,re.S)
                self.prompt=' '.join(mat.group(1).split()) if mat else 'Refer to the original language instruction.'
            else:
                self.v=Views(m,d,near_mm=near_mm);values=surfaces(np.roll(conditions(layout),goal))
                self.prompt='Put the warmest black bowl on the plate.'
            self.r=Rig(self.e,values=values,seed=rig_seed,views=self.v,legacy_pads=not contract)
    def _set_observer(self,g,observer_type):
        if self.contract:
            from .contact_diagnostics import ContactLog
            self.pad_reader=PhysicalPads(g.m)
            self.contact_log=ContactLog(g.m,self.geometry,self.directory is not None)
        else:
            self.pad_plane=PadPlane(g.m);self.surface=SurfaceBuffer(g.m);self.pad_force=PadForces()
            self.wrench=GripperResultants(g.m)
        self.observer=observer_type(self.e,g,self._tap)
    def _tap(self,tick,g,value):
        if self.contract:
            self.contact_log.tap(tick,g.d)
            self.tactile_window.append(tick,self.pad_reader.read(g.d))
        else:
            record(self,tick,g)
            self.pad_plane.push(tick,g)
    def __enter__(self):return self
    def close(self):
        self.r.close()
        if self.observer:self.observer.close()
        try:
            if self.contract:
                self.tactile_window.save(self.directory)
                self.contact_log.save(self.directory)
        finally:
            self.v.close()
            if self._stock_context:self._stock_context.__exit__(None,None,None)
            else:self.e.close()
    def __exit__(self,*args):self.close()
    def reply(self,cmd,names=(),frame=None,materialize=True):
        if frame is None and getattr(self,'contract',False) and 'feel_contact' in names:
            packet=self.r.packet(tuple(n for n in names if n!='feel_contact'))
            packet['feel_contact']=self.tactile_window.packet(self.r.t)
        else:
            packet=frame if frame is not None else self.r.packet(names)
        index=len(self.logs)
        public=dict(id=index,command=cmd,simulation_s=self.r.t,
                    proprio={k:v.tolist() for k,v in self.p.items()},sensors={})
        if index==0:
            public.update(instruction=self.prompt,mode=self.protocol,
                          actions='20 Hz row [dx, dy, dz, drx, dry, drz, gripper] in [-1,1]. Normalized OSC commands.',
                          synthetic=True,thermal_informative=self.domain!='stock')
        if index==0:
            public.update(geometry=self.geometry,touch_backend=self.backend,touch_format=self.touch_format,channels=list(NAMES),max_steps=1000,
                          frame='World metres, +x forward, +y robot left, +z up. Quaternions xyzw. Positive grip closes.')
            public['depth_range_mm']=[self.near_mm,self.far_mm]
            if self.domain in ('bowls', 'lab') and self.near_mm != 195:
                public['depth_method'] = 'pixel_center_two_sided'
            if self.domain=='stock':public.update(view_B=self.view_b,resolution=self.resolution)
            if self.protocol=='B':public['kit']=list(self.fixed)
            if self.contract:
                public.update(camera_channels=self.view_sources,contract=spec()['version'])
                public.pop('touch_backend',None)
            elif self.surface is not None:
                public['surface_formats']=[] if self.geometry=='fitted' else ['imprint','load32']
                public['optional_link_resultants']='wrench'
                public['optional_pad_force']='pad_force'
                public['skillbook77']='Two flat 77-point pads, local Fx/Fy/Fz in N, signed pad contacts including self.'
                public['pad_grid']='Physical pad projection, 32 by 32, closed edges. Includes self. No housing or partner labels.'
                if self.domain=='lab':public['lab_surface_formats']=public['surface_formats']
                public['surface_scope']='Inner face only. Check covered and pad_force for pad contacts. Use wrench to include finger housings and hand. Angular bins may also see housing.'
        if 'feel_contact' in packet and self.observer and not self.contract:
            packet=dict(packet)
            t=packet['feel_contact']['t_s']
            buf,opts=choose(self.observer,self,self.touch_opts)
            packet['feel_contact']=buf.packet(t,now=self.r.t,**opts)
            if self.touch_opts['format'] in ('imprint','load32'):
                packet['feel_contact']['format']=self.touch_opts['format']
        public,payload=attach_data(public,packet,self.directory,materialize)
        self.logs.append(public)
        return public,payload
    def handle(self,req):
        req=parse_alias(req)
        if self.finished:raise ValueError('Episode ended')
        if self.contract:enforce(req,self.pinned,NAMES)
        if not self.logs and req.get('op')!='begin':raise ValueError('Use begin first')
        op=req['op'];mode=self.protocol
        self.touch_opts={'format':self.touch_format}
        if 'touch' in req:
            if self.protocol not in ('C','E') or not self.observer:raise ValueError('Use C/E with a grid backend to vary tactile format')
            if not (op=='observe' and req.get('name')=='feel_contact' or op in ('move','move_to','set_grip') and 'feel_contact' in req.get('observe_after',[])):
                raise ValueError('Request feel_contact when using touch settings')
            if not isinstance(req['touch'],dict):raise ValueError('touch must be a JSON object')
            self.touch_opts.update(req['touch'])
        if self.geometry=='fitted' and self.touch_opts.get('format') in ('imprint','load32'):
            raise ValueError('Fitted meshes require direct projection. Use pad_grid or skillbook77.')
        if self.observer and not self.contract:
            buf,opts=choose(self.observer,self,self.touch_opts);buf.options(opts)
        if 'kit' in req and not (op=='begin' and mode=='B'):raise ValueError('Only B may choose its kit, at begin')
        if op=='begin':
            if self.logs:raise ValueError('Already started')
            if 'kit' in req:
                kit=tuple(dict.fromkeys(req['kit']))
                if not kit or not set(kit)<=set(NAMES):raise ValueError('Select at least one known channel')
                self.fixed=kit
            return self.reply('begin',NAMES if mode=='A' else self.fixed if mode=='B' else ())
        if op=='observe':
            if mode not in ('C','E'):raise ValueError('Use automatic returns with A or B')
            key=req['name']
            if key not in NAMES:raise ValueError('Unknown observation')
            if 'move_id' in req:
                x=next((data for j,t,data in self.keep if j==req['move_id'] and self.r.t-t<=2.000001),None)
                if x is None or key not in x:raise ValueError('Requested move record not buffered')
                # Only the requested past sensor is replayed, proprioception remains current.
                return self.reply('observe_at',frame={key:x[key]})
            return self.reply('observe',(key,))
        if op in ('move','move_to','set_grip'):
            request=tuple(dict.fromkeys(req.get('observe_after',())))
            if not set(request)<=set(NAMES) or (request and mode!='E'):raise ValueError('Only E supports observe_after')
            if op=='move':
                a=np.asarray(req['actions'],dtype='float64')
                if a.ndim!=2 or a.shape[1]!=7 or not 1<=len(a)<=1000 or not np.isfinite(a).all() or np.max(abs(a))>1:
                    raise ValueError('Expected 1..1000 normalized 7D rows in [-1,1]')
                n=len(a)
            else:
                n=req.get('steps',1 if op=='set_grip' else 20)
                goal=np.asarray(req['xyz_m'] if op=='move_to' else self.p['robot0_eef_pos'],dtype=float)
                grip=float(req.get('grip',0))
                rot=np.asarray(req.get('quat_xyzw',self.p['robot0_eef_quat']),dtype=float)
                if type(n)!=int or not 1<=n<=1000 or goal.shape!=(3,) or rot.shape!=(4,) or not np.isfinite(np.r_[goal,grip,rot]).all() or abs(grip)>1 or np.linalg.norm(rot)<1e-6:
                    raise ValueError('Use finite xyz_m, xyzw, -1..1 gripper and 1..1000 steps')
                orientation=R.from_quat(rot)
            if len(self.actions)+n>1000:raise ValueError('Episode limit')
            for j in range(n):
                row=a[j] if op=='move' else control(self.p,orientation,goal,grip)
                obs,_,_,_=self.e.step(row)
                if self.contract:self.tactile_window.check((len(self.actions)+1)*.05)
                self.actions.append(row);self.p=proprio(obs)
                # Ignore the intermediate LIBERO reward. In the lab it denotes only placement.
            if not self.contract and mode in ('C','E'):
                record=self.r.packet(('sense_heat','listen','feel_contact'))
                self.keep.append((len(self.logs),self.r.t,record))
            return self.reply(op,NAMES if mode=='A' else self.fixed if mode=='B' else request)
        if op in ('finish','give_up'):
            estimate=req.get('estimate',-1)
            if type(estimate)!=int:raise ValueError('Use an integer estimate')
            self.finished=True
            self.score=self.r.plant.score(estimate) if self.domain=='lab' else {'success':int(self.e.check_success())}
            self.score.update(steps=len(self.actions),action_sha=sha(np.asarray(self.actions)),end_sha=sha(self.e.get_sim_state()))
            if op=='give_up':self.score['success']=0
            v,x=self.reply(op)
            # No judge fields during action selection. Only terminal success is released.
            v['success']=int(self.score['success'])
            return v,x
        raise ValueError('Unknown command')

def replay(src,protocol='E',touch_backend='pads77',touch_format='map'):
    src=Path(src)
    r=json.loads((src/'lab_demo.json').read_text())
    data=np.load(src/'policy_replay.npz');frames=np.load(src/'lab_sensors.npz')
    if touch_backend!='pads77':
        if touch_backend!='grid16':raise ValueError('Verification records are for pads77 or grid16')
        grids=np.load(src/'grid/lab_grid.npz');pads=grids['stats' if touch_format=='summary' else 'grid'].astype('<f4')
        if touch_format=='raw':pads=grids['grid'][...,[2,0,1]].transpose(0,1,4,2,3)
    with Episode('lab',protocol,r['seed'],r['target'],r['endpoint'],touch_backend=touch_backend,touch_format=touch_format) as e:
        e.handle({'op':'begin'})
        j=0;checks=0;pressed=None;buffered=0;rgb_first_pass=[]
        def check(reply):
            nonlocal checks
            p,values=reply
            for k,x in values.items():
                ref=frames[f'{j}_{k}']
                if k=='feel_contact':ref=ref[-1] if touch_backend=='pads77' else pads[j*5]
                if k.startswith('look_') and not np.array_equal(x,ref):
                    # A platform GL warm-up can perturb edge pixels. Always report
                    # the first-pass mismatch and insist on an exact second render.
                    err=abs(x.astype('i4')-ref.astype('i4'))
                    pix=int((err.max(-1)>0).sum())
                    rgb_first_pass.append(dict(camera=k,step=j,changed_pixels=pix,max_channel=int(err.max())))
                    assert int(err.max())<=1 and pix<=100,(k,j,pix,err.max())
                    x=e.v.read(k)
                assert np.array_equal(x,ref), (k,j)
                checks+=1
        for line in r['log']:
            if line['command'] in NAMES:
                if protocol in ('C','E'):check(e.handle(dict(op='observe',name=line['command'])))
            elif line['command']=='move':
                t=int(round(line['t']*20))
                req=line['channels']
                rows=data['actions'][j:t];j=t
                res=e.handle(dict(op='move',actions=rows,observe_after=req if protocol=='E' else []))
                check(res)
                if protocol=='C':
                    for k in req:check(e.handle(dict(op='observe',name=k)))
                if protocol=='E' and line['phase']=='press':
                    pressed=(res[0]['id'],res[1]['listen'],e.r.t)
                elif protocol=='E' and pressed is not None:
                    prev,old,when=pressed
                    meta,ret=e.handle(dict(op='observe',name='listen',move_id=prev))
                    assert np.array_equal(ret['listen'],old) and abs(meta['sensors']['listen']['age_s']-(e.r.t-when))<1e-7
                    buffered+=1;pressed=None
                assert np.array_equal(np.concatenate(list(e.p.values())),data['proprio'][j])
        x,_=e.handle(dict(op='finish',estimate=r['estimate']))
        assert x['success'] and e.score['end_sha']==r['end_sha'] and e.score['action_sha']==r['action_sha']
        return dict(protocol=protocol,touch_backend=touch_backend,touch_format=touch_format,exact_packet_comparisons=checks,exact_history_packets=buffered,
                    commands=j,rgb_first_pass_mismatches=rgb_first_pass,end_sha=e.score['end_sha'],action_sha=e.score['action_sha'],success=x['success'])

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--domain',choices=['lab','bowls','stock'],default='lab')
    p.add_argument('--mode',choices=list('ABCE'),default='E')
    for n,v in [('seed',321),('goal',0),('layout',0),('endpoint',4)]:p.add_argument('--'+n,type=int,default=v)
    p.add_argument('--code');p.add_argument('--demo',type=int)
    p.add_argument('--task');p.add_argument('--suite',default='libero_90');p.add_argument('--out',default='packets')
    p.add_argument('--view-b',choices=['front','high_left'],default='front')
    p.add_argument('--resolution',type=int,choices=LIBERO_RESOLUTIONS,help='Native square RGB and depth size for LIBERO only')
    p.add_argument('--near-mm',type=int,default=None,help='Locked by the benchmark profile. 195 is for legacy captures outside the contract.')
    p.add_argument('--verify')
    p.add_argument('--contract',action='store_true');p.add_argument('--fixed')
    p.add_argument('--geometry',choices=['stock','fitted','compliant'],default='stock')
    p.add_argument('--touch',default='grid16',choices=['pads77','grid8','grid16','grid32','surface32'])
    p.add_argument('--format',default=None,choices=['link_force','optical','map','summary','raw','wrench','pad_force','imprint','load32','pad_grid','skillbook77'])
    a=p.parse_args()
    if a.format is None:a.format='skillbook77' if a.contract else 'pad_grid' if a.geometry=='fitted' else 'map'
    if a.verify:
        if a.geometry!='stock':p.error('Reference packets use stock geometry. Use fit_replay to check fitted.')
        print(json.dumps(replay(a.verify,a.mode,a.touch,a.format)));return
    stdio(lambda: Episode(a.domain,a.mode,a.seed,a.goal,a.endpoint,a.layout,a.suite,a.task,a.out,a.touch,a.format,a.code,a.demo,a.view_b,a.near_mm,a.geometry,a.contract,a.fixed,resolution=a.resolution),a.out)
if __name__=='__main__':main()
