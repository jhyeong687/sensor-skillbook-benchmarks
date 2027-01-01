"""v3 readout, clock and camera contract checks. No simulator is started."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace as Object
import tempfile
import unittest
import xml.etree.ElementTree as ET

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kit.contact_readout import medoid_index, interval, ContactArchive, ContactReadout
from kit.contracts import enforce, spec
from kit.optical import optical
from skillbook import describe, Benchmark, list_tasks

CASES = json.loads(Path(__file__).with_name('contact_cases.json').read_text())


def case(code):
    x = CASES[code]
    def stream(rows):
        return Object(data=[((x['end_tick']-4+i)/100., None, np.array(r,'<f4')) for i,r in enumerate(rows)])
    return Object(wrench=stream(x['links_N']), pad_force=stream(x['pads_N']), geometry='stock')


def read(code, fmt='link_force'):
    t = CASES[code]['end_tick'] / 100.
    return ContactReadout(case(code),fmt).packet(t,t,format=fmt)


class ForceChecks(unittest.TestCase):
    def test_retained_physics_and_friction(self):
        f = CASES['G4']
        c = np.array(f['contacts'])
        s = c[(c[:,0] == 1174) & (c[:,1] == 0) & (c[:,2] == 0)]
        self.assertEqual(len(s), 3)
        # Reconstruct signed unit normal from gap and pad surface relative to the midpoint.
        n = 2*(s[:,11:14]-s[:,3:6])/s[:,10,None]
        normal = (n*s[:,6:9]).sum(axis=1)
        shear = np.linalg.norm(s[:,6:9]-normal[:,None]*n,axis=1)
        np.testing.assert_allclose(np.linalg.norm(n, axis=1),1.,atol=1e-10)
        np.testing.assert_allclose(normal,s[:,9],atol=1e-8)
        np.testing.assert_allclose(shear/normal,2.,atol=1e-8)
        raw = s[:,6:9].sum(axis=0)
        np.testing.assert_allclose(raw,f['pads_N'][3][0],rtol=1e-6)
        self.assertAlmostEqual(np.linalg.norm(raw),1399.742849,places=5)
        self.assertLess(raw[2],0.)
        with np.load(ROOT/'reference/stock_contact/traces/task_037_demo_00.npz') as z:
            xml = ET.fromstring(str(z['xml']))
        self.assertEqual(xml.find('.//option').get('cone'),'elliptic')
        pad = xml.find(".//geom[@name='gripper0_finger1_pad_collision']")
        self.assertEqual(float(pad.get('friction').split()[0]),2.)

    def test_real_windows(self):
        out = read('G4')
        self.assertEqual((out['t_s'],out['age_s'],out['window_end_s']), (11.73,.02,11.75))
        self.assertAlmostEqual(np.linalg.norm(out['value'][0]),28.212,places=3)
        self.assertEqual(np.linalg.norm(read('G4','pad_force')['value']),0.)
        self.assertEqual(np.linalg.norm(read('G2','pad_force')['value']),0.)
        self.assertTrue((np.linalg.norm(read('G2')['value'][:2],axis=1)>20).all())
        # A sustained large force on the hand must not be clipped away.
        self.assertAlmostEqual(np.linalg.norm(read('K2')['value'][2]),516.951,places=3)

    def test_causal_and_joint(self):
        a = np.array(CASES['G4']['links_N'])
        for x in (a, a[::-1], a*1.e5, a[:,::-1]):
            ref = [sum(np.linalg.norm(v-w) for w in x) for v in x]
            i = int(medoid_index(x))
            self.assertAlmostEqual(ref[i],min(ref))
        self.assertEqual(medoid_index(np.zeros((5,3,3))),4)
        f = case('G4')
        f.wrench.data.append((11.76,None,np.full((3,3),1.e6)))
        self.assertEqual(len(interval(f.wrench.data,11.75)),5)
        o = ContactReadout(f,'link_force')
        np.testing.assert_array_equal(o.packet(11.75,format='link_force')['value'],read('G4')['value'])
        del f.wrench.data[1]
        with self.assertRaises(ValueError):o.packet(11.75,format='link_force')
        with self.assertRaises(ValueError):medoid_index(np.full((5,3,3),np.nan))
        self.assertEqual(len(interval([(0.,None,None)],0.)),1)

    def test_host_archive(self):
        a = ContactArchive()
        q = case('G4')
        raw = []
        for i,(w,p) in enumerate(zip(q.wrench.data,q.pad_force.data)):
            raw.append(w[2])
            a.add(Object(data=[(i*.01,None,w[2])]),Object(data=[(i*.01,None,p[2])]))
        with tempfile.TemporaryDirectory() as d:
            a.save(d)
            with np.load(Path(d)/'contact-raw.npz',allow_pickle=False) as z:
                np.testing.assert_array_equal(z['link_force_N'],raw)
                self.assertEqual(z['pad_force_N'].shape,(5,2,3))
                self.assertGreater(np.linalg.norm(z['pad_force_N'][3,0]),1399)

    def test_optical_mask(self):
        depth = np.zeros((2,32,32))
        bg,valid = optical(depth,[True,False])
        self.assertFalse(bg[1].any())
        self.assertTrue((bg[0] == bg[0,0,0,0]).all() and bg[0].min()>0)
        depth[0,5:9,7:25] = .00022
        v,valid = optical(depth,[True,True])
        self.assertTrue(np.any(v[0]!=bg[0]))
        np.testing.assert_array_equal(v[1],bg[0])
        with self.assertRaises(ValueError):optical(depth,[0,1])

    def test_static_manifests(self):
        cfg = spec()
        rig = json.loads((ROOT/'kit/rig.json').read_text())
        plan = json.loads((ROOT/'kit/stock_mount_plan.json').read_text())
        for k in ['high_left']:
            cam=rig['camera'][k]
            self.assertEqual([cam['xyz'],cam['aim'],cam['vfov']],plan['candidates'][k])
        for key,p in cfg['profiles'].items():
            for k in rig['benchmark_profiles'][key]:
                self.assertEqual(rig['benchmark_profiles'][key][k],p[k])
        for task in [r['id'] for r in list_tasks()]+['Heat','lab','M3L']:
            b=Benchmark(task,mode='B')
            self.assertIsNone(b._p)
            self.assertEqual(len(b.spec['channels']),7)
            self.assertEqual(b.spec['fixed'][0],'look_right' if task=='Heat' else 'look_left')
            self.assertEqual(b.spec['channels']['feel_contact']['format'],'pad_grid' if task=='M3L' else 'link_force')
        self.assertEqual(describe('Heat',mode='B',fixed=['look_left'])['fixed'],['look_left'])
        for kw in [dict(fixed=['look_left']), dict(mode='B',fixed=[]),
                   dict(mode='B',fixed=['look_left']*2), dict(tactile='optical',geometry='fitted')]:
            with self.assertRaises(ValueError):Benchmark('Heat',**kw)
        with self.assertRaises(ValueError):Benchmark('M3L',tactile='link_force')
        for req in [dict(move_id=1),dict(touch={}),dict(kit=['look_left']),dict(op='move',actions=[[],[]])]:
            with self.assertRaises(ValueError):enforce(req,True,cfg['channels'])

if __name__ == '__main__':
    unittest.main(verbosity=2)
