"""Depth contract, exact cutoffs, and packet failures without moving a robot."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

K = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(K))
from kit.contracts import spec, VERSION
from kit.config import RIG
from kit.optics import metric_to_mm, Views
from kit.lab.camera import LabViews
from kit.mounted import MountedViews
from kit.bridge import Episode
from skillbook import describe, Benchmark
from check_delivery import panda, client


class Depth(unittest.TestCase):
    def test_native_libero_raster(self):
        # A fake renderer records the requested dimensions and supplies arrays.
        # No model, graphics context or simulation is created.
        for size in (256, 128):
            p = describe('G2', resolution=size)['profile']
            with patch('kit.optics.mj.Renderer') as constructor:
                ren = constructor.return_value
                views = MountedViews.for_profile(None, None, p, view='high_left', near_mm=70)
                constructor.assert_called_once_with(None, width=size, height=size)
                rgb = np.arange(size*size*3, dtype='uint8').reshape(size, size, 3)
                ren.render.return_value = rgb
                with patch.object(views, 'pose') as pose:
                    for key in ('look_left', 'look_right', 'look_wrist'):
                        np.testing.assert_array_equal(views.read(key), rgb)
                    pose.assert_called_once_with('high_left')
                depth = np.arange(size*size, dtype='uint16').reshape(size, size) % 1500 + 100
                ren.render.return_value = depth.astype('float32')/1000
                np.testing.assert_array_equal(views.read('measure_depth'), depth)
                self.assertEqual([q.kwargs['camera'] for q in ren.update_scene.call_args_list],
                                 ['agentview', 'agentview', 'robot0_eye_in_hand', 'robot0_eye_in_hand'])
                views.close()

    def test_ranges(self):
        config = spec()
        for task, name, bounds in [('O1', 'LIBERO', [70, 2000]), ('Heat', 'Heat', [40, 2000]),
                                   ('lab', 'lab', [40, 2000]), ('M3L', 'M3L', [70, 500])]:
            self.assertEqual(config['profiles'][name]['depth_mm'], bounds)
            self.assertEqual(describe(task)['profile']['depth_mm'], bounds)
            self.assertEqual(RIG['benchmark_profiles'][name]['depth_mm'], bounds)
            cmd = [sys.executable, str(K/'benchmark.py'), 'info', task]
            info = json.loads(subprocess.check_output(cmd))
            self.assertEqual(info['version'], VERSION)
            self.assertEqual(info['detail']['depth_mm'], bounds)
            args = info['command_if_opened']
            if name != 'M3L':
                self.assertEqual(int(args[args.index('--near-mm')+1]), bounds[0])
        self.assertEqual(RIG['measure_depth']['range_m'], [.04, 2.])
        for p in ('paired_bowls', 'lab'):
            self.assertEqual(RIG['profiles'][p]['depth_range_mm'], [40, 2000])

    def test_bounds_before_rounding(self):
        for dtype in (np.float32, np.float64):
            for lo, hi in [(40, 2000), (70, 2000), (195, 2000)]:
                near, far = dtype(lo/1000), dtype(hi/1000)
                a = np.array([[np.nan, np.inf, -np.inf, 0., -1e-5, np.nextafter(near, dtype(0))],
                              [near, near+.00049, near+.00051, .2938, far, np.nextafter(far, dtype(3))]], dtype)
                with np.errstate(all='raise'):
                    out = metric_to_mm(a, lo, hi)
                np.testing.assert_array_equal(out, [[0]*6, [lo, lo, lo+1, 294, hi, 0]])
                self.assertEqual(out.dtype, np.dtype('<u2'))
            for invalid in [(0, 100), (20, 20), (2000, 100), (40, 65536)]:
                with self.assertRaises(ValueError):
                    metric_to_mm(a, *invalid)

    def test_source_selection(self):
        with patch('kit.optics.mj.Renderer') as renderer, patch.object(Views, 'surface') as surface:
            render = renderer.return_value
            raw = np.array([[.03999, .040, .06537, .070, .19499, .195, 2., 2.001]], 'f4')
            render.render.return_value = raw
            surface.return_value.capture.return_value = raw
            for cls in (Views, LabViews, MountedViews):
                surface.reset_mock()
                renderer.reset_mock()
                view = cls(None, None)
                lo = 70 if cls == MountedViews else 40
                self.assertEqual(view.near_mm, lo)
                np.testing.assert_array_equal(view.read('measure_depth'), metric_to_mm(raw, lo, 2000))
                if cls is MountedViews:
                    surface.assert_not_called()
                    render.update_scene.assert_called_with(None, camera='robot0_eye_in_hand', scene_option=view.opt)
                else:
                    surface.return_value.capture.assert_called_once_with(None)
                    render.render.assert_not_called()
                np.testing.assert_array_equal(view.read('look_wrist'), raw)
                legacy = cls(None, None, near_mm=195)
                np.testing.assert_array_equal(legacy.read('measure_depth'), [[0, 0, 0, 0, 0, 195, 2000, 0]])
            render.disable_depth_rendering.reset_mock()
            render.render.side_effect = RuntimeError('camera')
            with self.assertRaises(RuntimeError):
                view.read('measure_depth')
            render.disable_depth_rendering.assert_called_once()

    def test_no_overrides(self):
        for domain, wrong in [('stock', [40, 195]), ('bowls', [70, 195]), ('lab', [70, 195])]:
            for near in wrong:
                with self.assertRaisesRegex(ValueError, 'locks the wrist depth range'):
                    Episode(domain=domain, protocol='A', contract=True, near_mm=near, touch_format='skillbook77')

    def test_packet_checks(self):
        for task in ('Heat', 'lab', 'G2'):
            b = Benchmark(task, mode='B', fixed=['measure_depth'])
            with tempfile.TemporaryDirectory() as temp:
                b.record = Path(temp)
                e = panda(b, b.record)
                req = {'op': 'begin'}
                reply, values = e.handle(req)
                lo, hi = b.spec['profile']['depth_mm']
                self.assertEqual(reply['depth_range_mm'], [lo, hi])
                if task in ('Heat', 'lab'):
                    self.assertEqual(reply['depth_method'], 'pixel_center_two_sided')
                    with self.assertRaisesRegex(ValueError, 'Wrist depth method'):
                        client(b, req, dict(reply, depth_method='old'))
                with self.assertRaisesRegex(ValueError, 'Wrist depth range'):
                    client(b, req, dict(reply, depth_range_mm=[195, 2000]))
                frame = values['measure_depth']
                for value in (0, lo, hi, lo-1, hi+1):
                    frame[0, 0] = value
                    np.savez(b.record/reply['file'], **values)
                    if value in (0, lo, hi):
                        data, meta = client(b, req, reply)
                        self.assertEqual(meta['depth_range_mm'], [lo, hi])
                        self.assertEqual(data['measure_depth'][0, 0], value)
                    else:
                        with self.assertRaisesRegex(ValueError, 'outside'):
                            client(b, req, reply)


if __name__ == '__main__':
    unittest.main(verbosity=2)
