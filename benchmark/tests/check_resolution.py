"""Offline configuration checks. Standard library only, no environment or episode."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kit.contracts import enforce, profile_for, spec
from skillbook import Benchmark, describe, list_tasks


class Resolution(unittest.TestCase):
    def assert_size(self, p, size):
        self.assertEqual(p['resolution'], size)
        self.assertEqual(p['rgb_shapes'], {name: [size, size, 3] for name in
                                          ('look_left', 'look_right', 'look_wrist')})
        self.assertEqual(p['depth_shape'], [size, size])
        self.assertEqual(p['depth_mm'], [70, 2000])

    def test_all_tasks(self):
        tasks = list_tasks()
        self.assertEqual(len(tasks), 130)
        for task in tasks:
            base = Benchmark(task['id'])
            self.assertIsNone(base._p)
            self.assert_size(base.spec['profile'], 256)
            alt = Benchmark(task['id'], resolution=128)
            self.assertIsNone(alt._p)
            self.assert_size(alt.spec['profile'], 128)
            # The spec, camera identities and mode must otherwise be identical.
            for key in ('rgb_shapes', 'depth_shape', 'resolution'):
                alt.spec['profile'].pop(key)
                base.spec['profile'].pop(key)
            self.assertEqual(base.spec, alt.spec)
            self.assertEqual(base.args[base.args.index('--resolution')+1], '256')
            self.assertEqual(alt.args[alt.args.index('--resolution')+1], '128')

    def test_options_and_isolation(self):
        config = spec()
        for size in (128, 256, 128):
            self.assert_size(profile_for(config, 'LIBERO', size), size)
            self.assert_size(config['profiles']['LIBERO'], 256)
        for bad in ('128', 256., True, 0, 224, 384, 768):
            with self.assertRaises(ValueError):
                describe('G2', resolution=bad)
        for name in ('Heat', 'lab', 'M3L'):
            self.assertNotIn('--resolution', Benchmark(name).args)
            for size in (128, 256):
                with self.assertRaises(ValueError):
                    Benchmark(name, resolution=size)
        for op in ('begin', 'observe', 'move'):
            with self.assertRaisesRegex(ValueError, 'Resolution'):
                enforce({'op': op, 'resolution': 128}, False, config['channels'])

    def test_info(self):
        cmd = [sys.executable, '-B', str(ROOT/'benchmark.py'), 'info']
        for geometry in ('stock', 'fitted', 'compliant'):
            for args, size in (([], 256), (['--resolution', '128'], 128),
                               (['--resolution', '256'], 256)):
                start = ['--demo', '0'] if geometry == 'stock' else ['--layout', '9']
                info = json.loads(subprocess.check_output(
                    [*cmd, 'O2', '--geometry', geometry, *args, *start]))
                self.assert_size(info['detail'], size)
                self.assertEqual(info['detail'], describe('O2', geometry=geometry, resolution=size)['profile'])
                plan = info['command_if_opened']
                self.assertEqual(plan[plan.index('--resolution')+1], str(size))
                self.assertEqual(plan[plan.index('--geometry')+1], geometry)
                self.assertEqual(plan[plan.index('--view-b')+1], 'high_left')
        for task, size in (('G2', 224), ('Heat', 128), ('lab', 256), ('M3L', 128)):
            r = subprocess.run([*cmd, task, '--resolution', str(size)], capture_output=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn(b'--resolution', r.stderr)
        self.assertNotIn('mujoco', sys.modules)


if __name__ == '__main__':
    unittest.main(verbosity=2)
