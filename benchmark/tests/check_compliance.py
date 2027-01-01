"""Verify the native MuJoCo contact model using MJCF compilation only.

Reconstruct each coefficient from compiled arrays, independent of the generator.
No forward solve, episode, randomization, callback, policy or control signal.
"""
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path
import argparse
import csv
import gc
import json
import os
import sys
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np

K=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(K))
from kit.alignment import local_model
from kit.contact_mount import prepare_mounted
from kit.pad_window import PhysicalPads

FINGERS=('gripper0_finger1_pad_collision','gripper0_finger2_pad_collision',
         'gripper0_finger1_collision','gripper0_finger2_collision')


def verify_native(m):
    # Independent eligibility matrix from the compiled masks and body graph.
    a,b=m.geom_contype,m.geom_conaffinity
    keep=(a[:,None]&b[None,:])!=0
    keep=keep|keep.T
    members=[m.geom(n).id for n in FINGERS]
    finger=np.isin(np.arange(m.ngeom),members)
    keep&=(finger[:,None]|finger[None,:])
    owner=m.geom_bodyid
    weld=m.body_weldid[owner]
    parent=m.body_weldid[m.body_parentid[weld]]
    keep&=weld[:,None]!=weld[None,:]
    if not (m.opt.disableflags & int(mj.mjtDisableBit.mjDSBL_FILTERPARENT)):
        rel=(weld[:,None]==parent[None,:]) & (weld[:,None]!=0) & (weld[None,:]!=0)
        keep&=~(rel|rel.T)
    for sig in m.exclude_signature:
        mask=(owner[:,None]==int(sig)>>16)&(owner[None,:]==(int(sig)&65535))
        keep&=~(mask|mask.T)
    g1,g2=m.pair_geom1,m.pair_geom2
    actual=np.zeros_like(keep)
    actual[g1,g2]=True
    assert np.array_equal(actual|actual.T,keep) and m.npair==keep.sum()//2
    assert np.all(m.pair_dim==4)
    np.testing.assert_allclose(m.pair_friction[:,:3],np.tile([1,1,.005],(m.npair,1)))
    assert (m.pair_margin==0).all() and (m.pair_gap==0).all()
    assert m.opt.impratio==20 and m.opt.timestep==.002
    # Direct form decoded as in MuJoCo 3.3 engine_core_constraint.c
    d=m.pair_solimp[:,0]
    assert np.array_equal(d,m.pair_solimp[:,1]) and ((d>.0001)&(d<.9999)).all()
    w=m.body_invweight0[owner[g1],0]+m.body_invweight0[owner[g2],0]
    rn=w*(1-d)/d
    rt=rn/m.opt.impratio
    layers=1+(finger[g1]&finger[g2]).astype(int)
    kb=-m.pair_solref[:,0]/(d*d)
    bb=-m.pair_solref[:,1]/d
    bt=-m.pair_solreffriction[:,1]/d
    assert not m.pair_solreffriction[:,0].any()
    # g is signed gap. This coefficient multiplies -g in the quadratic branch.
    gain=kb*d/rn*layers
    cx=bb/rn*layers
    h=m.opt.timestep
    np.testing.assert_allclose(gain,20000.,atol=1e-7,rtol=1e-10)
    np.testing.assert_allclose(cx-h*gain,2*np.sqrt(.01*20000.),rtol=1e-10)
    np.testing.assert_allclose(layers/rn,h*cx,rtol=1e-10)
    np.testing.assert_allclose(bt/rt*layers,cx*np.sqrt(20.),rtol=1e-10)
    pairs=np.isin(g1,members[:2]) | np.isin(g2,members[:2])
    assert pairs.any() and np.isin(members,np.r_[g1,g2]).all()
    assert np.any((layers==2)&pairs)
    return dict(pairs=m.npair,pad_pairs=int(pairs.sum()),two_layers=int((layers==2).sum()),
                removed_positive_margins=int((np.maximum(m.geom_margin[g1],m.geom_margin[g2])>0).sum()),
                min_d='%.9g'%d.min(),max_d='%.9g'%d.max(),single_depth_N_per_mm='%.8g'%(gain.min()/1000))


def lab_fixture(xml):
    """Attach actual cell and instrument assets to a reference XML, without an environment."""
    x=ET.fromstring(xml)
    for asset,names in [('sample_cell',['sample_cell_1_main','sample_cell_2_main']),
                        ('meter_dock',['meter_dock_1_main'])]:
        src=K/'kit/lab'/(asset+'.xml')
        item=ET.parse(src)
        for node in item.find('asset'):
            if node.get('file'):
                node.set('file',str((src.parent/node.get('file')).resolve()))
            x.find('asset').append(node)
        for name in names:
            body=deepcopy(item.find(".//body[@name='object']"))
            body.set('name',name)
            for child in body.iter():
                if child is not body and child.get('name'):
                    child.set('name',name[:-4]+child.get('name'))
            if asset=='sample_cell' and body.find('joint') is None:
                ET.SubElement(body,'joint',type='free',damping='0.0005')
            x.find('worldbody').append(body)
    return ET.tostring(x,encoding='unicode')


def reject(what):
    try:
        what()
    except (ValueError,AssertionError):
        return
    raise AssertionError('Accepted a changed model')


def validate(key):
    lab=key=='lab-fixture'
    rec='task_000_demo_00' if lab else key
    with np.load(K/'reference/stock_contact/traces'/(rec+'.npz'),allow_pickle=False) as z:
        xml=local_model(str(z['xml']))
    if lab:
        xml=lab_fixture(xml)
    new,verify=prepare_mounted(xml,'compliant')
    model=mj.MjModel.from_xml_string(new)
    verify(model)
    PhysicalPads(model)
    row=dict(record=key,**verify_native(model))
    if lab:
        partners={model.geom(i).name for i in np.r_[model.pair_geom1,model.pair_geom2]}
        assert 'meter_dock_1_button' in partners
        for j in (1,2):
            assert any(n.startswith('padfit_sample_cell_%d_main_'%j) for n in partners)
    if key=='task_039_demo_00':
        for attr in ('pair_solref','pair_solimp','pair_solreffriction','pair_friction',
                     'pair_margin','pair_gap','actuator_forcerange','body_mass','dof_damping'):
            array=getattr(model,attr)
            val=array.flat[-1]
            array.flat[-1]=val+.01
            reject(lambda:verify(model))
            array.flat[-1]=val
        wrong=model.pair_geom2[0]
        model.pair_geom2[0]=model.geom('padfit_skin_1').id
        reject(lambda:verify(model))
        model.pair_geom2[0]=wrong
        g=model.geom(FINGERS[0])
        g.pos[1]+=.0001
        reject(lambda:PhysicalPads(model))
        g.pos[1]-=.0001
        verify(model)
    del verify,model
    if key.endswith('00'):
        gc.collect()
    return row


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--workers',type=int,default=1,choices=(1,2,3,4))
    p.add_argument('--save',type=Path)
    p.add_argument('--quick',action='store_true')
    args=p.parse_args()
    keys=sorted(f.stem for f in (K/'reference/stock_contact/traces').glob('task_*_demo_*.npz'))
    assert len(keys)==265 and len({v[:8] for v in keys})==130
    keys=['lab-fixture']+(['task_039_demo_00','task_037_demo_00'] if args.quick else keys)
    rows=[]
    def collect(iterator):
        for i,row in enumerate(iterator):
            rows.append(row)
            if i%25==0:print('verified',row['record'],i+1,'/',len(keys),flush=True)
    if args.workers==1:
        collect(map(validate,keys))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            collect(pool.map(validate,keys))
    if args.save:
        if args.quick:raise ValueError('The stored manifest must cover the complete set')
        with args.save.open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
    else:
        with (K/'reference/setup/contact-models.csv').open() as f:
            today={r['record']:r for r in csv.DictReader(f)}
        for r in rows:
            for k,v in r.items():
                ref=today[r['record']][k]
                if ref!=str(v):
                    np.testing.assert_allclose(float(ref),float(v),rtol=1e-6,atol=1e-9)
    print('Verified',len(rows)-1,'archived XML files,',sum(r['pairs'] for r in rows[1:]),
          'finger pairs plus one lab fixture. No episodes or dynamics.')


if __name__=='__main__':
    main()
