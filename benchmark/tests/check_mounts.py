"""Verify fixed mounts in each archived XML without creating a MuJoCo episode."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
import json

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kit.contact_mount import instrument, FACES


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
        face = tip.find(f"site[@name='{FACES[i]}']")
        same(vec(face,'pos'),[0,-sign*.009,-.015])
        same(vec(face,'pos')-vec(pad,'pos'),[0,-sign*.004,0])
        for site in (face,):
            assert site.get('group')=='5' and vec(site,'rgba')[-1]==0
            x,y=vec(site,'xyaxes').reshape(2,3)
            same(np.cross(x,y),[0,sign,0])
        offsets=vec(tip,'pos')+vec(face,'pos')
        positions.append(offsets[1]+vec(slider,'range'))
        tip.remove(face)
    # Apart from two removed sites, even the XML element order must be identical.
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


if __name__=='__main__':
    count=0
    for src in sorted((ROOT/'reference/stock_contact/traces').glob('task_*.npz')):
        with np.load(src,allow_pickle=False) as z:
            count+=xml_record(str(z['xml']))
    assert count==265
    print(f'{count} stored Panda XMLs, {check_m3l()} M3L cells, attachment and dimensions OK')
