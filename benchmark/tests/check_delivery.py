"""Exercise the v5 JSON/NumPy readers with inert fixtures. No simulated motion.

Run under .venv/bin/python (panda) and env-m3l/bin/python (insertion).
The object named e.e below is only a function that advances an integer counter.
No MjData, simulation, remote calls or policy are created.
"""
from io import StringIO
from pathlib import Path
from types import SimpleNamespace as Record
from unittest.mock import patch
import json,sys,tempfile
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from skillbook import Benchmark
from kit.contracts import spec
from kit.pad_window import PadWindow,SHAPE,WIDTH

CFG=spec()


def dummy(B,name):
    rule=B.spec['channels'][name]
    shape=rule['shape']
    if isinstance(shape,str):
        prof=B.spec['profile']
        shape=prof['rgb_shapes'][name] if name.startswith('look_') else prof['depth_shape']
    value=B.spec['profile']['depth_mm'][0] if name=='measure_depth' else list(B.spec['channels']).index(name)+1
    return np.full(shape,value,dtype=rule['dtype'])


def fill(e):
    w=e.tactile_window
    for j in range(w.width):
        value=np.zeros(SHAPE,'<f4')
        # One 2 ms impulse inside the first packet, quiet endpoints.
        if w.tick==3:value[1,35]=[.01,-.18,1401.]
        w.append(w.tick+1,value)


def panda(B,folder):
    from kit.bridge import Episode
    profile=B.spec['profile']
    e=Episode.__new__(Episode)
    e.__dict__.update(contract=True,domain=profile['domain'],protocol=B.mode,logs=[],p={},finished=False,
        actions=[],fixed=tuple(B.spec['fixed']),pinned=True,observer=True,geometry=B.spec['geometry'],backend='grid16',
        view_b='high_left',resolution=profile.get('resolution'),near_mm=profile['depth_mm'][0],far_mm=profile['depth_mm'][1],view_sources=profile['camera_channels'],prompt='Fixture',
        tactile_window=PadWindow(archive=True),directory=folder,touch_format='skillbook77')
    def packet(names):
        assert 'feel_contact' not in names
        return {name:dict(value=dummy(B,name),t_s=e.r.t) for name in names}
    e.r=Record(t=0.,packet=packet)
    def increment(row):
        fill(e)
        e.r.t=round(e.r.t+.05,8)
        return {},None,None,None
    e.e=Record(step=increment)
    return e


def insertion(B,folder):
    from m3l_interface import Session,NAMES
    e=Session.__new__(Session)
    e.__dict__.update(contract=True,pinned=True,mode=B.mode,id=0,finished=False,done=False,t=0.,start=0.,dt=.022,
        profile='seven',fmt='skillbook77',directory=folder,step=0,
        b=Record(get_proprio=lambda: np.zeros(9),mj_data=Record(time=0.)),names=NAMES,view_sources=B.spec['profile']['camera_channels'],
        tactile_window=PadWindow('insertion',archive=True),fixed=tuple(B.spec['fixed']),
        extra=Record(one=lambda n:dict(value=dummy(B,n),t_s=e.t),advance=lambda:fill(e)))
    def increment(row):
        e.b.mj_data.time+=e.dt
        return {},None,False,False,{}
    e.e=Record(step=increment)
    return e


def client(B,req,reply):
    B._p=Record(stdin=StringIO(),stdout=StringIO(json.dumps(reply)+'\n'))
    try:return B._request(req)
    finally:B._p=None


def exchange(B,e,req):
    reply,payload=e.handle(req)
    B.record=e.directory
    data,meta=client(B,req,reply)
    assert set(data)-{'proprio','instruction'}==set(payload)
    assert meta['raw_bytes']==sum(q.nbytes for q in payload.values())
    assert not set(meta).intersection({'goal','endpoint','targets','partner','seed','state','layout','score','contact'})
    for name,array in payload.items():
        np.testing.assert_array_equal(data[name],array)
        if name!='feel_contact':
            np.testing.assert_array_equal(data[name],dummy(B,name))
            continue
        tag=meta['sensors'][name];tick=e.tactile_window.tick
        count=e.tactile_window.width if tick else 1
        assert tag['format']=='skillbook77' and array.shape==(count,*SHAPE)
        assert array.nbytes==count*1848
        assert tag['sample_times_s']==[i/500 for i in range(tick-count+1,tick+1)]
        if tick==count:
            assert np.count_nonzero(array)==3
            np.testing.assert_array_equal(array[3,1,35],np.array([.01,-.18,1401.],'<f4'))
        else:
            assert not array.any()
        assert not set(tag).intersection({'object','mask','event','peak','contact','valid','partner','target'})
        for bad in [dict(sample_times_s=tag['sample_times_s'][:-1]),dict(sample_times_s=[tag['t_s']+.002]*count),
                    dict(rate_hz=100),dict(sides=['R','L']),dict(select='latest')]:
            changed=dict(reply,sensors={**reply['sensors'],name:{**tag,**bad}})
            try:client(B,req,changed)
            except ValueError:pass
            else:raise AssertionError('Bad clock or metadata accepted')
    return reply


def test(task,make,resolution=None):
    n=0
    for geometry in Benchmark(task).spec['profile']['geometry']:
        for mode,fixed in [('A',None),('B',None),('B',['look_right']),('C',None),('E',None)]:
            with tempfile.TemporaryDirectory() as path:
                b=Benchmark(task,geometry=geometry,mode=mode,fixed=fixed,resolution=resolution)
                e=make(b,Path(path))
                e.tactile_window.append(0,np.zeros(SHAPE))
                reply=exchange(b,e,{'op':'begin'});n+=1
                assert reply['contract']==CFG['version'] and reply['camera_channels']==b.spec['profile']['camera_channels']
                if b.spec['name']=='LIBERO':
                    assert reply['resolution']==(resolution or 256)
                    try:client(b,{'op':'begin'},dict(reply,resolution=128 if resolution is None else 256))
                    except ValueError as error:assert 'resolution' in str(error)
                    else:raise AssertionError('Mismatched camera resolution accepted')
                if mode=='B':assert reply['kit']==b.spec['fixed']
                if mode in ('C','E'):
                    for key in CFG['channels']:
                        exchange(b,e,dict(op='observe',name=key));n+=1
                move=dict(op='move',actions=[[0.]*len(b.spec['profile']['actions'])])
                for bad in [dict(op='observe',name='feel_contact',move_id=0),dict(op='observe',name='feel_contact',touch={}),
                            dict(op='begin',kit=['look_right']),dict(move,actions=move['actions']*2),
                            dict(move,touch={'format':'optical'}),dict(move,resolution=128),dict(move,observe_after=['x'])]:
                    try:e.handle(bad)
                    except ValueError:pass
                    else:raise AssertionError('Contract override accepted')
                assert e.tactile_window.tick==0
                first=exchange(b,e,dict(move,observe_after=['feel_contact']) if mode=='E' else move);n+=1
                if mode=='A' and b.spec['name']=='LIBERO':
                    assert first['raw_bytes']=={256:794168,128:253496}[reply['resolution']]
                if mode=='C':assert not first['sensors'] and first['raw_bytes']==0
                if mode in ('C','E'):
                    for _ in range(2):exchange(b,e,{'op':'observe','name':'feel_contact'});n+=1
                last=exchange(b,e,move);n+=1
                if mode in ('C','E'):
                    assert not last['sensors'] and last['raw_bytes']==0
                    if make is insertion:e.done=True
                    exchange(b,e,{'op':'observe','name':'feel_contact'});n+=1
                assert not (e.directory/'contact-raw.npz').exists()
                e.tactile_window.save(e.directory)
                with np.load(e.directory/'contact-raw.npz',allow_pickle=False) as z:
                    assert len(z['tick'])==1+e.tactile_window.width*2
                    assert z['force_N'][4,1,35,2]==1401. and np.count_nonzero(z['force_N'])==3
                    np.testing.assert_array_equal(z['time_s'],z['tick']/500.)
    return n


def pin_adapter():
    # Static compilation only. No data allocation or call to the real step function.
    from kit.pad_window import PhysicalPads
    import m3l_sensors as sensors
    model=sensors.mj.MjModel.from_xml_path(str(ROOT/'ext/tactile_envs/tactile_envs/assets/insertion/scene.xml'))
    pad=PhysicalPads(model,'insertion')
    assert len(pad.ids)==2048
    name='touch_left'
    previous=model.site(name).quat.copy()
    model.site(name).quat[:]=[1.,0.,0.,0.]
    try:PhysicalPads(model,'insertion')
    except ValueError:pass
    else:raise AssertionError('Rotated sensor was accepted')
    model.site(name).quat[:]=previous
    pad=PhysicalPads(model,'insertion')
    # Isolate callback order and rejection of a divergent auxiliary state.
    def signal(t,d):
        assert d.counter==t
        field=np.zeros(SHAPE)
        if t==2:field[0,0,1]=3.25
        window.append(t,field)
    def increment(m,d):
        assert isinstance(d,Record)
        d.counter+=1
    extra=sensors.Extra.__new__(sensors.Extra)
    extra.b=Record(mj_data=Record(ctrl=np.ones(3),counter=11))
    extra.d=Record(ctrl=np.zeros(3),counter=0)
    extra.m=object()
    extra.audio=Record(push=lambda:None)
    extra.tick=0
    extra.next=1
    extra.tap=signal
    window=PadWindow('insertion')
    signal(0,extra.d)
    with patch.object(sensors.mj,'mj_step',increment),patch.object(sensors,'state',lambda m,d:d.counter):
        extra.advance()
        assert np.array_equal(extra.b.mj_data.ctrl,extra.d.ctrl)
        v=window.packet(.022)['value']
        assert v[1,0,0,1]==3.25 and np.count_nonzero(v)==1
        extra.d.counter+=1
        try:extra.check()
        except RuntimeError:pass
        else:raise AssertionError('Diverging auxiliary sample clock was accepted')
    print('2,048 pin tiles, both axes, 11 timed callbacks and divergent state rejection OK')


if __name__=='__main__':
    if sys.argv[1:]==['panda']:
        with patch('kit.bridge.proprio',lambda x:{}):
            print(sum(test(task,panda) for task in ['G2','Heat','lab'])+test('G2',panda,128), 'Panda mock packets OK')
    elif sys.argv[1:]==['insertion']:
        sys.path.insert(0,str(ROOT/'extras'))
        pin_adapter()
        b=Benchmark('M3L')
        with patch('m3l_interface.rgb',lambda e:dummy(b,'look_left')):
            print(test('M3L',insertion),'M3L mock packets OK')
    else:raise SystemExit('Choose panda or insertion')
