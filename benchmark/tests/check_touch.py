"""Offline unit and contract checks. Requires NumPy only. Does not open a simulator."""
from pathlib import Path
import json
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kit.skillbook_touch import (EPS_M, LAYOUT, SPAN_M, describe_packet, distribute,
                                from_insertion, positions, weights)
from kit.messages import attach_data
from skillbook import Benchmark, describe, list_tasks


class TouchChecks(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(Path(__file__).with_name("point_example.json").read_text())

    def test_recorded_cylinder(self):
        ex = self.record
        xy = np.array([ex["local_xy_mm"]]) / 1000
        ids, w = weights(xy)
        np.testing.assert_array_equal(ids[0] + 1, ex["site_ids_1based"])
        np.testing.assert_allclose(w[0], ex["weight"], rtol=0, atol=2e-14)
        np.testing.assert_allclose(1000 * positions()[ids[0]], ex["site_xy_mm"], atol=1e-10)
        out = distribute([0], xy, [ex["force_N"]])
        np.testing.assert_array_equal(out[0, ids[0]], ex["axis_values_N"])
        self.assertEqual(np.count_nonzero(np.any(out != 0, axis=-1)), 3)
        self.assertFalse(out[1].any())
        np.testing.assert_allclose(out[0].sum(axis=0, dtype=float), ex["sum_N"], atol=1e-7)

    def test_shape_frame_and_units(self):
        self.assertEqual(LAYOUT.shape, (77, 2))
        self.assertEqual(len(np.unique(LAYOUT, axis=0)), 77)
        self.assertEqual(EPS_M, .00065)
        for kind in SPAN_M:
            self.assertTrue((abs(positions(kind)) <= np.array(SPAN_M[kind]) / 2).all())
            near, w = weights(positions(kind), kind)
            np.testing.assert_array_equal(near[:, 0], np.arange(77))
            self.assertTrue(np.all(w > 0))
            np.testing.assert_allclose(w.sum(axis=1), 1., rtol=0, atol=1e-14)
            values = distribute([], [], [], kind)
            self.assertFalse(values.any())
            meta = describe_packet(dict(value=values, select="latest", t_s=0.), kind)
            env, arrays = attach_data(dict(simulation_s=0., sensors={}),
                                      {"feel_contact": meta}, materialize=False)
            self.assertEqual(env["raw_bytes"], 1848)
            packet = env["sensors"]["feel_contact"]
            self.assertEqual(packet["sides"], ["L", "R"])
            self.assertEqual(packet["fields"], ["Fx", "Fy", "Fz"])
            self.assertEqual(packet["shape"], [2, 77, 3])
            self.assertEqual(packet["dtype"], "float32")
            self.assertEqual(packet["units"], "N")
            self.assertEqual(packet["format"], "skillbook77")
            self.assertTrue(arrays["feel_contact"].flags.c_contiguous)
            self.assertNotIn("value", packet)

    def test_signed_loads_superpose_on_each_side(self):
        xy = [[.001, -.001], [.001, -.001], [.0081, -.008], [0., 0.]]
        load = [[1., 2., 10.], [-1., -2., -10.], [3., -4., -5.], [-3., 4., 5.]]
        out = distribute([0, 0, 0, 1], xy, load)
        np.testing.assert_allclose(out.sum(axis=1, dtype=float), load[2:], atol=1e-6)
        self.assertEqual(np.count_nonzero(out[0, :, 2] < 0.), 3)
        self.assertEqual(np.count_nonzero(out[1, :, 2] > 0.), 3)

    def test_corner_boxes_insertion(self):
        # Collision box row increases along +Z, hence the first row has positive V.
        boxes = np.zeros((2, 32, 32, 3))
        boxes[0, 0, 0] = [1., -2., 3.]
        boxes[1, -1, -1] = [-2., 5., -3.]
        xy = np.array([[-1., 1.], [1., -1.]]) * [0.022, 0.0375] * (15.5 / 32)
        want = distribute([0, 1], xy, [boxes[0, 0, 0], boxes[1, -1, -1]], "insertion")
        np.testing.assert_array_equal(from_insertion(boxes), want)
        self.assertFalse(from_insertion(boxes * 0).any())

    def test_invalid(self):
        for args in [([2], [[0, 0]], [[0, 1, 2]]), ([], [], [[0, 1, 2]]),
                     ([1], [[0, np.nan]], [[0, 1, 2]]), ([1], [[0, 1]], [[0, 1, np.inf]]),
                     ([1], [[0, 1]], [[0, 1]])]:
            with self.assertRaises(ValueError):
                distribute(*args)
        with self.assertRaises(ValueError):
            from_insertion(np.zeros((32, 32, 3)))
        with self.assertRaises(ValueError):
            describe("O1", tactile="unknown")

    def test_benchmark_contract(self):
        tasks = list_tasks()
        self.assertEqual((len(tasks), len(list_tasks(selected=True))), (130, 15))
        for code in [t["id"] for t in tasks] + ["lab", "Heat", "M3L"]:
            spec = describe(code)
            self.assertEqual(len(spec["channels"]), 7)
            self.assertEqual(spec["channels"]["feel_contact"]["shape"], [11 if code=="M3L" else 25,2,77,3])
        for code in ("O1", "G2", "lab", "Heat", "M3L"):
            env = Benchmark(code)
            self.assertIsNone(env._p)
            self.assertEqual(env.spec["geometry"], "stock" if code=="M3L" else "compliant")
            self.assertEqual(env.args[env.args.index("--tactile")+1],"skillbook77")
            for fmt in ("optical", "link_force", "pad_force", "pad_grid"):
                with self.assertRaises(ValueError):Benchmark(code,tactile=fmt)
        self.assertEqual(describe("O1",geometry="stock")["geometry"],"stock")
        with self.assertRaises(ValueError):describe("M3L",geometry="fitted")


if __name__ == "__main__":
    unittest.main(verbosity=2)
