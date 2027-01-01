"""Verify fixed mounts in each archived XML without creating a MuJoCo episode."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
import json

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kit.contact_mount import instrument, palm_residual, mount_bases, ROOTS, FACES, WRIST


def vec(node,key):
    return np.fromstring(node.get(key,''),sep=' ')


def same(x,y):
    np.testing.assert_allclose(x,y,atol=1.e-9,rtol=0)


def xml_record(xml):
    before = ET.fromstring(xml)
    after = ET.fromstring(instrument(xml))
    positions = []
    for i,sign in enumerate((1,-1)):
        arm = 'left' if sign==1 else 'right'
        finger = after.find(f".//body[@name='gripper0_{arm}finger']")
        tip = finger.find(f"body[@name='gripper0_finger_joint{i+1}_tip']")
        pad = tip.find(f"geom[@name='gripper0_finger{i+1}_pad_collision']")
        slider = finger.find(f"joint[@name='gripper0_finger_joint{i+1}']")
        same(vec(slider,'axis'),[0,1,0])
        same(vec(pad,'quat'),[0,0,0,1])
        same(vec(pad,'size'),[.008,.004,.008])
        root = finger.find(f"site[@name='{ROOTS[i]}']")
        face = tip.find(f"site[@name='{FACES[i]}']")
        same(vec(root,'pos'),vec(slider,'pos'))
        same(vec(face,'pos'),[0,-sign*.009,-.015])
        same(vec(face,'pos')-vec(pad,'pos'),[0,-sign*.004,0])
        for site in (root,face):
            assert site.get('group')=='5' and vec(site,'rgba')[-1]==0
            x,y=vec(site,'xyaxes').reshape(2,3)
            same(np.cross(x,y),[0,sign,0])
        offsets=vec(tip,'pos')+vec(face,'pos')
        positions.append(offsets[1]+vec(slider,'range'))
        finger.remove(root)
        tip.remove(face)
    # Apart from four removed sites, even the XML element order must be identical.
    assert ET.tostring(before)==ET.tostring(after)
    same(np.asarray(positions[0])-positions[1][::-1],[-.001,.079])
    return 1


def check_m3l():
    base=ROOT/'ext/tactile_envs/tactile_envs/assets/insertion'
    scene=ET.parse(base/'scene.xml')
    for side in ('left','right'):
        body=scene.find(f".//body[@name='{side}_pad']")
        site=body.find(f"body[@name='{side}_silicone_pad']/site[@name='touch_{side}']")
        same(vec(site,'zaxis'),[0,1,0])
        nodes=ET.parse(base/f'{side}_pad_collisions.xml').findall('geom')
        assert len(nodes)==1024
        xyz=np.array([vec(g,'pos') for g in nodes])
        assert len(np.unique(xyz,axis=0))==1024
        dims=np.array([vec(g,'size') for g in nodes])
        same(np.max(xyz+dims,axis=0)-np.min(xyz-dims,axis=0),[.022,.008,.0375])
        for idx,pitch in ((0,.022/32),(2,.0375/32)):
            axis=np.unique(xyz[:,idx])
            assert len(axis)==32
            same(np.diff(axis),pitch)
    return 2048


def check_axes():
    # Two oppositely facing pads. The wrist basis is rotated relative to the world.
    frames=[np.array([[-1.,0,0],[0,0,sgn],[0,sgn,0]]) for sgn in (1,-1)]
    frames.append(np.array([[0.,1,0],[-1,0,0],[0,0,1]]))
    for mat in frames:
        same(np.linalg.det(mat),1.)
    centres=[np.array([0.,.02*sgn,-.01]) for sgn in (1,-1)]
    sites={name:SimpleNamespace(xmat=m) for name,m in zip((*ROOTS,WRIST),frames)}
    for i,name in enumerate(FACES):
        sites[name]=SimpleNamespace(xmat=frames[i],xpos=centres[i]-.004*frames[i][:,2])
    data=SimpleNamespace(site=sites.__getitem__)
    same(mount_bases(data,centres,frames),frames)
    sites[FACES[0]].xpos[0]+=.0005
    try:mount_bases(data,centres,frames)
    except ValueError:pass
    else:raise AssertionError('misplaced pad accepted')
    # Equal and opposite normal loads cancel at the wrist, not at the fingers.
    same(palm_residual(np.zeros(3),np.array([[0.,0.,40.],[0.,0.,40.]]),frames),np.zeros(3))
    records=json.loads((ROOT/'tests/contact_cases.json').read_text())
    for case in records.values():
        for signals in np.asarray(case['links_N']):
            wrist=frames[-1].T@sum(m@x for m,x in zip(frames,signals))
            same(palm_residual(wrist,signals[:2],frames),signals[2])


if __name__=='__main__':
    check_axes()
    count=0
    for src in sorted((ROOT/'reference/stock_contact/traces').glob('task_*.npz')):
        with np.load(src,allow_pickle=False) as z:
            count+=xml_record(str(z['xml']))
    assert count==265
    print(f'{count} stored Panda XMLs, {check_m3l()} M3L cells, frame and balance checks OK')
