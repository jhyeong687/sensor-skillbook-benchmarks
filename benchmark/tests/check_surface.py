"""Static optics fixtures only. No policy, actions, dynamics or scoring."""
from pathlib import Path
import sys
import unittest

import mujoco as mj
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kit.optics import GROUP, metric_to_mm
from kit.pixel_surface import SurfaceCamera, _triangles


class Coverage(unittest.TestCase):
    def project(self, xyz, reverse=False):
        # Unit focal length, pixel (1,1) is the principal ray.
        buf = np.empty((3,5))
        tags = np.full((3,3), -1, np.int32)
        depth = np.full((3,3), np.inf)
        faces = np.array([[2,1,0] if reverse else [0,1,2]], np.int32)
        _triangles(np.array(xyz, dtype=float), 0, 3, faces, 0, 1, np.eye(3),
                   np.zeros(3), 1., depth, tags, 22, buf, np.empty(3, np.uint8))
        self.assertTrue(np.array_equal(np.isfinite(depth), tags == 22))
        return depth

    def test_subpixel_silhouette_both_windings(self):
        for sign in (1, -1):
            # A screen-space edge just 0.0001 pixel from the centre.
            x = .00001 * sign
            triangle = [[x, -.1, .1], [x, .1, .1], [.1, .01, .1]]
            a = self.project(triangle)
            b = self.project(triangle, reverse=True)
            np.testing.assert_allclose(a,b)
            if sign > 0:
                self.assertTrue(np.isinf(a[1,1]))
            else:
                self.assertAlmostEqual(.1, a[1,1])

    def test_perspective_and_clipping(self):
        self.assertAlmostEqual(self.project([[-.1,-.1,.1],[.1,-.1,.1],[0,.1,.3]])[1,1], .2)
        self.assertAlmostEqual(self.project([[-.1,-.1,.2],[.1,-.1,.2],[0,.1,-.1]])[1,1], .05)
        self.assertTrue(np.isinf(self.project([[-1,-1,-1],[1,-1,-1],[0,1,-1]])).all())
        self.assertTrue(np.isinf(self.project([[0,0,1],[0,0,1],[0,0,1]])).all())

    def test_scene(self):
        model = mj.MjModel.from_xml_string("""
        <mujoco>
          <asset><mesh name="slope" vertex="-.05 -.06 0 .05 -.06 0 0 .06 0 0 0 .04"/></asset>
          <worldbody>
            <camera name="test" fovy="71"/>
            <geom group="1" type="plane" pos="0 0 -1" size="2 2 .1"/>
            <geom group="1" type="cylinder" pos=".11 .04 -.38" size=".06 .05" euler="23 19 8"/>
            <geom group="1" type="box" pos="-.11 -.04 -.26" size=".05 .08 .03" euler="34 2 28"/>
            <geom group="1" type="mesh" mesh="slope" pos="0 .08 -.31"/>
            <geom group="1" type="box" pos="0 0 -.025" size=".003 .003 .005"/>
            <geom group="0" type="sphere" pos="0 0 -.01" size=".009"/>
            <geom group="1" type="box" pos="0 0 -.01" size=".01 .01 .001" rgba="1 1 1 0"/>
          </worldbody>
        </mujoco>""")
        data = mj.MjData(model)
        mj.mj_forward(model, data)
        for w,h in [(47,35),(48,36)]:
            camera = SurfaceCamera(model, 0, w, h, GROUP)
            image, ids = camera.capture(data,audit=True)
            np.testing.assert_array_equal(image, camera.capture(data))
            self.assertEqual(set(np.unique(ids)), set(range(5)))
            self.assertEqual(metric_to_mm(image,40,2000)[h//2,w//2], 0)
            for y,x in np.ndindex(image.shape):
                ray = np.array([x+.5-w*.5,h*.5-y-.5,-h/(2*np.tan(np.deg2rad(35.5)))])
                ray /= np.linalg.norm(ray)
                k = np.empty(1, np.int32)
                t = mj.mj_ray(model,data,np.zeros(3),ray,GROUP,True,-1,k)
                self.assertAlmostEqual(image[y,x], -t*ray[2], places=10)
            # No state is retained between frames. Moving the old near object
            # away reveals the background directly, including the centre pixel.
            old = data.geom_xpos[4].copy()
            data.geom_xpos[4,0] += 10.
            self.assertGreater(camera.capture(data)[h//2,w//2], .5)
            data.geom_xpos[4] = old
            np.testing.assert_array_equal(image, camera.capture(data))


if __name__ == '__main__':
    unittest.main(verbosity=2)
