"""M3L native Insertion-v0, with the same JSON touch options as LIBERO."""
from pathlib import Path
import sys, argparse, numpy as np, json
from collections import deque
import contextlib
with contextlib.redirect_stdout(sys.stderr):
    from m3l_acquire import create,reset,rgb,close,BASE,ID,OOD
sys.path.insert(0,str(BASE))
from kit.tactile import Buffer,from_m3l
from kit.skillbook_touch import from_insertion,describe_packet
from kit.messages import attach_data,parse_alias,stdio
from m3l_sensors import Extra,NAMES
from kit.pad_window import PhysicalPads,PadWindow
from kit.contracts import spec,resolve,enforce
from m3l_physical import Taxels
NATIVE=('look_left','feel_contact')
class Session:
    def __init__(self,mode='E',seed=20101,group='id',out=None,fmt='map',profile='seven',contract=False,fixed=None):
        if profile not in ('native','seven'):raise ValueError('profile')
        self.profile=profile;self.names=NAMES if profile=='seven' else NATIVE
        if mode not in ('A','B','C','E'):raise ValueError('mode')
        self.mode=mode;self.directory=None if out is None else Path(out)
        if self.directory:
            self.directory.mkdir(exist_ok=True,parents=True)
            if any(self.directory.iterdir()):raise FileExistsError('Use an empty output directory')
        self.done=False;self.finished=False;self.success=False
        self.fixed=('look_left','sense_heat','feel_contact','listen') if profile=='seven' else ('feel_contact',);self.memo=deque(maxlen=8)
        self.contract=contract;self.pinned=fixed is not None
        if contract:
            if profile!='seven':raise ValueError('The benchmark requires all seven sensor interfaces')
            cfg=spec()
            fmt,chosen=resolve(cfg,'M3L',mode,'stock',fmt,fixed)
            if mode=='B':self.fixed=chosen
            self.view_sources=cfg['profiles']['M3L']['camera_channels']
        elif fixed is not None:raise ValueError('Use --fixed with --contract')
        self.step=0;self.t=0.;self.id=0;self.fmt=fmt
        self.e=create(ID if group=='id' else OOD);self.b=self.e.unwrapped
        x=reset(self.e,seed)
        self.start=float(self.b.mj_data.time);self.dt=(self.b.skip_frame+1)*float(self.b.sim.opt.timestep)
        if self.contract:
            self.tactile_window=PadWindow('insertion',archive=self.directory is not None)
            self.pad_reader=PhysicalPads(self.b.sim,'insertion')
            self._tap(0,self.b.mj_data)
            self.extra=Extra(self.b,tap=self._tap)
        else:
            self.window=Buffer('M3L original touch_grid, symlog off',32,1./self.dt,
                               '6,32,32 = Rxyz,Lxyz. No symlog.')
            self.taxels=Taxels(self.b.sim) if self.profile=='seven' else None
            self.tiles=Buffer('M3L pad box resultants',32,1./self.dt,'side,row,column,axis') if self.taxels else None
            if self.taxels is None and self.fmt in ('pad_grid','skillbook77'):raise ValueError('physical tactile formats require seven profile')
            self.extra=Extra(self.b) if profile=='seven' else None
        self.record(x)
    def _tap(self,tick,data):
        if abs(float(data.time)-self.start-tick*.002)>1e-7:
            raise RuntimeError('Unexpected substep clock')
        self.tactile_window.append(tick,self.pad_reader.read(data))
    def __enter__(self):return self
    def close(self):
        if self.extra is not None:self.extra.close()
        close(self.e)
        if self.contract:self.tactile_window.save(self.directory)
    def __exit__(self,*a):self.close()
    def record(self,x):
        self.t=round(self.step*self.dt,8)
        if self.contract:
            if abs(self.b.mj_data.time-self.start-self.t)>1e-6:raise RuntimeError('M3L control clock mismatch')
            self.tactile_window.check(self.t)
            return
        raw=x['tactile']
        # Preserve native values as supplied. The independent site-force audit
        # of the accompanying three trajectories tests side and axis conventions.
        assert abs(self.b.mj_data.time-self.start-self.t)<1e-6
        self.window.append(self.t,from_m3l(raw),raw)
        if self.taxels:
            a,_,_=self.taxels.read(self.b.mj_data)
            raw=from_insertion(a.astype('<f4')) if not self.contract or self.fmt=='skillbook77' else np.empty(0)
            self.tiles.append(self.t,a,raw)
    def handle(self,user):
        r=parse_alias(user);op=r['op']
        if getattr(self,'contract',False):enforce(r,self.pinned,self.names)
        if self.finished:raise ValueError('Episode ended')
        if self.id==0 and op!='begin':raise ValueError('Begin first')
        if self.done and op not in ('finish','give_up') and not (self.contract and op=='observe'):raise ValueError('Simulator terminated. Use finish')
        if 'kit' in r and not(self.mode=='B' and op=='begin'):raise ValueError('Select an optional kit only at B begin')
        if 'touch' in r and (self.mode not in ('C','E') or not isinstance(r['touch'],dict) or
               not (op=='observe' and r.get('name')=='feel_contact' or op=='move' and 'feel_contact' in r.get('observe_after',()))):
            raise ValueError('Specify touch settings only with a C or E tactile request')
        if not self.contract:
            opts=dict(format=self.fmt);opts.update(r.get('touch',{}))
            points=opts['format']=='skillbook77'
            tile_mode=points or opts['format']=='pad_grid'
            if tile_mode:
                if self.tiles is None:raise ValueError('physical tactile formats require seven profile')
                opts['format']='raw' if points else 'map'
            self.window.options(opts)
        channels=();past=None;old=None;mode=self.mode
        if op=='begin':
            if self.id:raise ValueError('Already started')
            if mode=='B' and 'kit' in r:
                kit=tuple(dict.fromkeys(r['kit']))
                if not kit or not set(kit)<=set(self.names):raise ValueError('Select a nonempty subset of available channels')
                self.fixed=kit
            channels=self.names if mode=='A' else self.fixed if mode=='B' else ()
        elif op=='observe':
            if mode not in ('C','E') or r['name'] not in self.names:raise ValueError('Use C/E and an available channel')
            channels=(r['name'],)
            if 'move_id' in r:
                history=next(((t,record) for idx,t,record in self.memo if idx==r['move_id'] and self.t-t<=2.000001),None)
                if history is None:raise ValueError('Requested move record not buffered')
                past,old=history
                if channels[0]!='feel_contact' and channels[0] not in old:raise ValueError('Only touch, thermal and sound are buffered')
        elif op=='move':
            request=tuple(dict.fromkeys(r.get('observe_after',())))
            if not set(request)<=set(self.names) or (request and mode!='E'):raise ValueError('Only E may request available channels after a move')
            a=np.asarray(r['actions'],dtype=float)
            if a.ndim!=2 or a.shape[1]!=3 or not 1<=len(a)<=300-self.step or not np.isfinite(a).all() or abs(a).max()>1:raise ValueError('Expected normalized xyz triples within 300-step budget')
            for command in a.astype('<f4'):
                o,_,done,trunc,info=self.e.step(command)
                if self.extra is not None:self.extra.advance()
                self.step+=1;self.record(o)
                if done or trunc:
                    self.done=True;self.success=bool(info.get('is_success',False));break
            if not self.contract and mode in ('C','E'):
                record={k:self.extra.one(k) for k in ('sense_heat','listen')} if self.extra else {}
                self.memo.append((self.id,self.t,record))
            channels=self.names if mode=='A' else self.fixed if mode=='B' else request
        elif op in ('finish','give_up'):self.finished=True
        else:raise ValueError('Unknown op')
        public=dict(id=self.id,command=op,simulation_s=self.t,steps=self.step,proprio={'m3l':self.b.get_proprio().tolist()},
                    sensors={},terminated=self.done)
        if self.id==0:
            public.update(mode=mode,channels=list(self.names),instruction='Insert the held peg into its socket.',
            actions='The native M3L absolute normalized xyz action, [-1,1]. 22 ms per command. 300 steps.',
            sample_period_s=self.dt,touch_format=self.fmt,synthetic=True,profile=self.profile,thermal_informative=False)
            if self.contract:public.update(camera_channels=self.view_sources,contract=spec()['version'],geometry='stock')
            if mode=='B':public['kit']=list(self.fixed)
        packet={}
        for name in channels:
            if name=='look_left':packet[name]=dict(value=rgb(self.e),t_s=self.t,units='rgb8',source='native camera 0')
            elif name=='feel_contact':
                if self.contract:
                    packet[name]=self.tactile_window.packet(self.t)
                    continue
                target=self.tiles if tile_mode else self.window
                packet[name]=target.packet(self.t if past is None else past,self.t,**opts)
                if points:describe_packet(packet[name],'insertion')
                elif tile_mode:packet[name].update(format='pad_grid',cell_pitch_m=[.0006875,.001171875],
                    layout=('time,' if packet[name]['select']!='latest' else '')+'side,row(local z),column(local x),axis(touch site)',
                    convention='Native pad collision boxes 32x32, 22 x 37.5 mm. Summed solver contact force in the same axes as the native angular sensor. Not pressure.')
            else:packet[name]=old[name] if old is not None else self.extra.one(name)
        if self.finished:public['success']=int(self.success and op=='finish')
        self.id+=1
        return attach_data(public,packet,self.directory)
def verify(src):
    records=[]
    for i in (20100,20101,20102):
        ref=np.load(Path(src)/'grid'/f'm3l_touch_{i}.npz')
        with Session(seed=i,profile='native') as e:
            e.handle({'op':'begin'})
            a=ref['actions']
            items=checks=0
            for j in range(0,len(a),9):
                reply,x=e.handle(dict(op='move',actions=a[j:j+9].tolist(),observe_after=list(NATIVE)))
                t=reply['steps'];items+=1
                assert np.array_equal(x['look_left'],ref['rgb'][t])
                assert np.array_equal(x['feel_contact'],from_m3l(ref['native'][t]).astype('f'))
                assert np.max(abs(x['feel_contact']-ref['signed'][t]))<2e-5
                if e.done:break
                _,f=e.handle(dict(skill='feel_contact',touch={'format':'raw'}))
                assert np.array_equal(f['feel_contact'],ref['native'][t])
                _,s=e.handle(dict(op='observe',name='feel_contact',move_id=reply['id'],touch={'format':'summary'}))
                assert np.allclose(s['feel_contact'],ref['per_pad'][t],atol=3e-5)
                checks+=1
            x,_=e.handle(dict(op='finish'))
            assert x['steps']==len(a) and x['success']==int(i==20101)
            records.append(dict(seed=i,exact_rgb_map_pairs=items,raw_summary_pairs=checks,steps=x['steps'],success=x['success']))
    print(json.dumps({'M3L':records}),flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',default='packets');ap.add_argument('--mode',choices=list('ABCE'),default='E')
    ap.add_argument('--group',choices=['id','unseen'],default='id');ap.add_argument('--seed',type=int,default=20101)
    ap.add_argument('--format',choices=['summary','raw','map','grid16','grid8','pad_grid','skillbook77'],default='map');ap.add_argument('--verify')
    ap.add_argument('--profile',choices=['native','seven'],default='seven')
    ap.add_argument('--contract',action='store_true');ap.add_argument('--fixed')
    args=ap.parse_args()
    if args.verify:verify(args.verify)
    else:stdio(lambda:Session(args.mode,args.seed,args.group,args.out,args.format,args.profile,args.contract,args.fixed),args.out)
