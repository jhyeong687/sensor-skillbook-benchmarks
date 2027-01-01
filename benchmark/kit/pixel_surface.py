"""Optical-axis depth at pixel centres for the two 384 x 288 Panda extensions.

Use the visual meshes in model space, the current geometry poses and the calibrated
wrist camera. Evaluate coverage in float64, on both sides of each triangle. No
OpenGL depth buffer, ray query, semantic information or history is used here.
An audit can request the winning geometry indices separately from the image.
"""
import math

import mujoco as mj
import numpy as np
from numba import njit

MESH = int(mj.mjtGeom.mjGEOM_MESH)
BOX = int(mj.mjtGeom.mjGEOM_BOX)
PLANE = int(mj.mjtGeom.mjGEOM_PLANE)
CYLINDER = int(mj.mjtGeom.mjGEOM_CYLINDER)


@njit(cache=True)
def _triangles(vertices, start, nvert, faces, first, nface, transform, offset, f,
               depth, owners, geom, buf, codes):
    """Store (uZ, vZ, Z) for homogeneous edge tests, plus projected bounds.

    Integer (u,v) is a pixel centre. Only the *iteration bounds* are rounded.
    Triangle sides and the depth test use the original unrounded geometry.
    """
    height, width = depth.shape
    cx, cy = (width - 1)*.5, (height - 1)*.5
    for j in range(nvert):
        vx, vy, vz = vertices[start+j]
        a = transform[0, 0]*vx + transform[0, 1]*vy + transform[0, 2]*vz + offset[0]
        b = transform[1, 0]*vx + transform[1, 1]*vy + transform[1, 2]*vz + offset[1]
        z = transform[2, 0]*vx + transform[2, 1]*vy + transform[2, 2]*vz + offset[2]
        x, y = cx*z + f*a, cy*z + f*b
        buf[j, 0], buf[j, 1], buf[j, 2] = x, y, z
        # These halfspaces hold even behind the camera. Discard a triangle
        # only when all three vertices fail the same halfspace.
        codes[j] = ((x < 0) | ((y < 0) << 1) | ((x > (width-1)*z) << 2)
                    | ((y > (height-1)*z) << 3) | ((z <= 0) << 4))
        if z > 0:
            buf[j, 3], buf[j, 4] = x/z, y/z

    for j in range(first, first+nface):
        i0, i1, i2 = faces[j]
        if codes[i0] & codes[i1] & codes[i2]:
            continue
        z0, z1, z2 = buf[i0, 2], buf[i1, 2], buf[i2, 2]
        if min(z0, z1, z2) > 0:
            a, b, c = buf[i0, 3], buf[i1, 3], buf[i2, 3]
            u0 = math.ceil(max(0., min(a, b, c)))
            u1 = math.floor(min(width-1., max(a, b, c)))
            if u1 < u0:
                continue
            a, b, c = buf[i0, 4], buf[i1, 4], buf[i2, 4]
            v0 = math.ceil(max(0., min(a, b, c)))
            v1 = math.floor(min(height-1., max(a, b, c)))
            if v1 < v0:
                continue
        else:
            # A triangle crossing the camera plane may project outside the
            # bounds of its front vertices. Test the whole viewport safely.
            u0, u1, v0, v1 = 0, width-1, 0, height-1
        for v in range(v0, v1+1):
            dy0, dy1, dy2 = buf[i0, 1]-v*z0, buf[i1, 1]-v*z1, buf[i2, 1]-v*z2
            for u in range(u0, u1+1):
                dx0, dx1, dx2 = buf[i0, 0]-u*z0, buf[i1, 0]-u*z1, buf[i2, 0]-u*z2
                e0 = dx1*dy2 - dx2*dy1
                e1 = dx2*dy0 - dx0*dy2
                e2 = dx0*dy1 - dx1*dy0
                if min(e0, e1, e2) < 0 < max(e0, e1, e2):
                    continue
                # Barycentric weights on the 3D triangle, not linear screen Z.
                denom = e0 + e1 + e2
                if denom == 0:
                    continue
                z = (e0*z0 + e1*z1 + e2*z2) / denom
                if 0 < z < depth[v, u]:
                    depth[v, u] = z
                    if owners.size:
                        owners[v, u] = geom


@njit(cache=True)
def _primitive(kind, size, transform, offset, f, depth, owners, geom):
    """Analytic plane and finite cylinder. The mesh path handles boxes."""
    height, width = depth.shape
    cx, cy = (width-1)*.5, (height-1)*.5
    # Camera in object coordinates. Parameter Z of each unnormalised
    # direction (dx, dy, 1) is already optical depth.
    ox, oy, oz = -(transform.T @ offset)
    for v in range(height):
        b = (v-cy)/f
        for u in range(width):
            a = (u-cx)/f
            dx = transform[0, 0]*a + transform[1, 0]*b + transform[2, 0]
            dy = transform[0, 1]*a + transform[1, 1]*b + transform[2, 1]
            dz = transform[0, 2]*a + transform[1, 2]*b + transform[2, 2]
            hit = math.inf
            if kind == PLANE:
                if dz < 0:
                    z = -oz/dz
                    if ((size[0] <= 0 or abs(ox+z*dx) <= size[0]) and
                            (size[1] <= 0 or abs(oy+z*dy) <= size[1])):
                        hit = z
            else:
                radius, half = size[0], size[1]
                if dz != 0:
                    for h in (-half, half):
                        z = (h-oz)/dz
                        if 0 < z < hit and (ox+dx*z)**2 + (oy+dy*z)**2 <= radius**2:
                            hit = z
                qa, qb, qc = dx*dx + dy*dy, ox*dx + oy*dy, ox*ox + oy*oy - radius**2
                disc = qb*qb - qa*qc
                if qa > 0 and disc >= 0:
                    root = math.sqrt(disc)
                    for z in ((-qb-root)/qa, (-qb+root)/qa):
                        if 0 < z < hit and abs(oz+z*dz) <= half:
                            hit = z
            if 0 < hit < depth[v, u]:
                depth[v, u] = hit
                if owners.size:
                    owners[v, u] = geom


# Unit box half-extents. Each face is two triangles.
_CORNERS = ((np.arange(8)[:, None] >> np.arange(3)) % 2 * 2 - 1).astype(np.float64)
_BOX = np.array([[0,2,3], [0,3,1], [4,5,7], [4,7,6], [0,1,5], [0,5,4],
                 [2,6,7], [2,7,3], [0,4,6], [0,6,2], [1,3,7], [1,7,5]], np.int32)


class SurfaceCamera:
    """Centred, square-pixel perspective projection for the Heat and lab models."""

    def __init__(self, model, camera, width, height, group):
        m = self.m = model
        self.camera = camera
        self.shape = (height, width)
        if m.cam_orthographic[camera] or np.any(m.cam_sensorsize[camera]):
            raise ValueError('Expected a centred perspective camera defined by fovy')
        self.f = height / (2.*math.tan(math.radians(m.cam_fovy[camera]*.5)))
        self.planes = np.array([[self.f, 0., width*.5], [-self.f, 0., width*.5],
                                [0., self.f, height*.5], [0., -self.f, height*.5], [0., 0., 1.]])
        # Match the model's visible geometry groups, including translucent glass.
        # No task, object or material names are used.
        self.indices = np.flatnonzero(group[m.geom_group])
        self.types = m.geom_type[self.indices]
        if not np.isin(self.types, [MESH, BOX, PLANE, CYLINDER]).all():
            raise ValueError('Unexpected visible geometry in the wrist camera')
        self.half = m.geom_aabb[self.indices, 3:].copy()
        self.center = m.geom_aabb[self.indices, :3].copy()
        length = max(8, int(m.mesh_vertnum.max(initial=0)))
        self.buf = np.empty((length, 5))
        self.codes = np.empty(length, np.uint8)

    def capture(self, data, *, audit=False):
        """Return camera Z in metres. Indices are opt-in for offline checks."""
        m, cid, idx = self.m, self.camera, self.indices
        view = data.cam_xmat[cid].reshape(3, 3).T.copy()
        view[1:] *= -1  # image y down, optical z forward
        transform = view @ data.geom_xmat[idx].reshape(-1, 3, 3)
        offset = (data.geom_xpos[idx] - data.cam_xpos[cid]) @ view.T
        # Conservative frustum test of the local bounding box in camera space.
        centres = offset + (transform @ self.center[..., None])[..., 0]
        support = np.abs(self.planes @ transform) @ self.half[..., None]
        include = np.all(centres @ self.planes.T + support[..., 0] >= 0, axis=1)
        include |= self.types == PLANE
        opacity = m.geom_rgba[idx, 3].copy()
        mats = m.geom_matid[idx]
        opacity[mats >= 0] = m.mat_rgba[mats[mats >= 0], 3]
        z = np.full(self.shape, np.inf)
        owners = np.full(self.shape if audit else (0, 0), -1, dtype=np.int32)
        for n in np.flatnonzero(include & (opacity > 0)):
            i, kind = idx[n], self.types[n]
            rotation, translation = transform[n], offset[n]
            if kind == MESH:
                mesh = m.geom_dataid[i]
                _triangles(m.mesh_vert, m.mesh_vertadr[mesh], m.mesh_vertnum[mesh],
                           m.mesh_face, m.mesh_faceadr[mesh], m.mesh_facenum[mesh],
                           rotation, translation, self.f, z, owners, i, self.buf, self.codes)
            elif kind == BOX:
                _triangles(_CORNERS * m.geom_size[i], 0, 8, _BOX, 0, 12,
                           rotation, translation, self.f, z, owners, i, self.buf, self.codes)
            else:
                _primitive(kind, m.geom_size[i], rotation, translation, self.f, z, owners, i)
        return (z, owners) if audit else z
