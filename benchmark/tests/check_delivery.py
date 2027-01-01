"""Exercise the actual v3 message paths with local, inert adapters and saved vectors.

Run with .venv/bin/python tests/check_delivery.py panda and
env-m3l/bin/python tests/check_delivery.py insertion.
No robot, simulator instance, motion, policy or networking.
"""
from collections import deque
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as Record
from unittest.mock import patch

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kit.contracts import spec
from kit.tactile import Buffer
from skillbook import Benchmark
from check_readout import CASES, case

CFG=spec()


def dummy(B,name):
    rule=B.spec['channels'][name]
    shape=rule['shape']
    if isinstance(shape,str):
        prof=B.spec['profile']
        shape=prof['rgb_shapes'][name] if name.startswith('look_') else prof['depth_shape']
    return np.full(shape,list(B.spec['channels']).index(name)+1,dtype=rule['dtype'])


def make_panda(B,folder):
    from kit.bridge import Episode
    from kit.pad_plane import PadPlane
    k=B.spec['name']
    profile=B.spec['profile']
    e=Episode.__new__(Episode)
    e.__dict__.update(contract=True,domain=profile['domain'],protocol=B.mode,logs=[],p={},finished=False,
        actions=[],fixed=tuple(B.spec['fixed']),pinned=True,observer=True,geometry='stock',backend='grid16',
        view_b='high_left',near_mm=70,view_sources=profile['camera_channels'],prompt='Fixture',
        directory=folder,touch_format=B.spec['channels']['feel_contact']['format'])
    t=5.
    fixture=case('G2')
    e.wrench=fixture.wrench
    e.pad_force=fixture.pad_force
    e.surface=Record(data=[(r[0],None,np.zeros((2,32,32))) for r in e.wrench.data],
                     support=[(t,[False,True])])
    pad=PadPlane.__new__(PadPlane)
    Buffer.__init__(pad,'test',32,100,'stored')
    pad.flags=deque([(t,([False,False],[False,False]))])
    pad.append(t,np.zeros((2,32,32,3)),np.zeros((2,77,3),'<f4'))
    e.pad_plane=pad
    def packet(names):
        assert 'feel_contact' not in names
        return {name:dict(value=dummy(B,name),t_s=t) for name in names}
    e.r=Record(t=t,packet=packet)
    return e


def make_pin(B,folder):
    from m3l_interface import Session,NAMES
    e=Session.__new__(Session)
    t=.022
    tiles=Buffer('stored',32,1/t,'tiles')
    tiles.append(t,np.zeros((2,32,32,3)),np.zeros((2,77,3),'<f4'))
    e.__dict__.update(contract=True,pinned=True,mode=B.mode,id=0,finished=False,done=False,t=t,dt=t,
        profile='seven',fmt=B.spec['channels']['feel_contact']['format'],directory=folder,step=1,
        b=Record(get_proprio=lambda: np.zeros(9)),names=NAMES,view_sources=B.spec['profile']['camera_channels'],
        e=None,tiles=tiles,window=tiles,fixed=tuple(B.spec['fixed']),
        extra=Record(one=lambda n:dict(value=dummy(B,n),t_s=t)))
    return e


def exchange(B,e,req):
    reply,payload=e.handle(req)
    B.record=e.directory
    B._p=Record(stdin=StringIO(),stdout=StringIO(json.dumps(reply)+'\n'))
    try:data,meta=B._request(req)
    finally:B._p=None
    assert set(data)-{'proprio','instruction'}==set(payload)
    assert meta['raw_bytes']==sum(q.nbytes for q in payload.values())
    assert not set(meta).intersection({'goal','endpoint','targets','partner','seed','state','layout','score'})
    for name,array in payload.items():
        np.testing.assert_array_equal(data[name],array)
        if name!='feel_contact':np.testing.assert_array_equal(data[name],dummy(B,name))
        elif e.contract:
            rule=meta['sensors'][name]
            if rule['format']=='link_force':
                np.testing.assert_array_equal(array,np.array(CASES['G2']['links_N'][2],'<f4'))
                assert rule['t_s']==4.98 and rule['age_s']==.02
            if rule['format']=='optical':
                assert rule['valid']==[False,True] and not array[0].any() and array[1].all()
    return reply


def test(task,make):
    n=0
    for fmt in Benchmark(task).spec['profile']['touch_formats']:
        for mode in ('A','B','C','E'):
            with tempfile.TemporaryDirectory() as path:
                b=Benchmark(task,tactile=fmt,mode=mode)
                e=make(b,Path(path))
                reply=exchange(b,e,{'op':'begin'});n+=1
                assert reply['contract']=='3.0.0' and reply['camera_channels']==b.spec['profile']['camera_channels']
                if mode=='B':assert reply['kit']==b.spec['fixed']
                if mode in ('C','E'):
                    for key in CFG['channels']:
                        exchange(b,e,dict(op='observe',name=key));n+=1
                for bad in [dict(op='observe',name='feel_contact',move_id=0),dict(op='observe',name='feel_contact',touch={}),
                            dict(op='begin',kit=['look_right'])]:
                    try:e.handle(bad)
                    except ValueError:pass
                    else:raise AssertionError('Contract override accepted')
    return n


def check_force_path():
    """Independently rotate the saved local vectors. Mock just the solver call."""
    from kit.wrench import GripperResultants
    from kit.contact_mount import ROOTS,WRIST,FACES
    frames=[np.array([[-1.,0,0],[0,0,s],[0,s,0]]) for s in (1.,-1.)]
    frames.append(np.array([[0.,1,0],[-1,0,0],[0,0,1]]))
    g=GripperResultants.__new__(GripperResultants)
    g.pads=[0,1];g.hand=2;g.mounted=True;g.by_geom=np.array([0,1,2,-1])
    points=np.array([[0.,.02,0],[0.,-.02,0],[0.,0.,.1]])
    sites={k:Record(xmat=R) for k,R in zip((*ROOTS,WRIST),frames)}
    for j,name in enumerate(FACES):
        sites[name]=Record(xmat=frames[j],xpos=points[j]-.004*frames[j][:,2])
    d=Record(xpos=points,geom_xpos=points,xmat=frames,geom_xmat=frames,site=sites.__getitem__)
    contacts=[]
    for j in range(3):
        contacts.append(Record(efc_address=0,geom1=j if j==1 else 3,geom2=3 if j==1 else j,
                               pos=points[j],frame=np.eye(3)))
    contacts.append(Record(efc_address=0,geom1=0,geom2=1,pos=points[2],frame=np.eye(3)))
    # Nonsymmetric orthogonal frames expose accidental transpose errors.
    # MuJoCo stores three world axes as rows, not as columns.
    for j,c in enumerate(contacts):
        angle=.27*(j+1)
        co,si=np.cos(angle),np.sin(angle)
        c.frame=np.array([[co,si,0.],[-si,co,0.],[0.,0.,1.]])
    d.contact=contacts
    for example in CASES.values():
        for row in np.asarray(example['links_N']):
            ext=[R@v for R,v in zip(frames,row)]
            def fake(m,d,i,w):
                w.fill(0)
                world=np.array([0.,-7.,0.]) if i==3 else (-1 if i==1 else 1)*ext[i]
                w[:3]=d.contact[i].frame@world
            with patch('kit.wrench.mj.mj_contactForce',fake):
                out=g.measure(None,d)[:,:3]
            expected=row.copy();expected[:2,2]+=7.
            np.testing.assert_allclose(out,expected,atol=1e-8,rtol=0)
            np.testing.assert_allclose(g.last_wrist,frames[2].T@sum(ext),atol=1e-8,rtol=0)


if __name__=='__main__':
    if sys.argv[1:] == ['panda']:
        check_force_path()
        print(sum(test(task,make_panda) for task in ['G2','Heat','lab']), 'Panda packets OK')
    elif sys.argv[1:] == ['insertion']:
        sys.path.insert(0,str(ROOT/'extras'))
        b=Benchmark('M3L')
        with patch('m3l_interface.rgb',lambda e:dummy(b,'look_left')):
            print(test('M3L',make_pin),'M3L packets OK')
    else:
        raise SystemExit('Choose panda or insertion')
