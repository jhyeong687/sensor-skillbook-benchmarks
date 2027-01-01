"""Read-only Sensor Skillbook tactile projection. No simulation or labels here.

One time sample has shape [left/right, 77, Fx/Fy/Fz] and is in newtons.
The normalized SO-ARM101 layout is fitted to the projected face of each pad.
Local x,y,z denote U,V and compressive N. No image, depth or goal inputs.
"""
from functools import lru_cache
from pathlib import Path
import numpy as np

LAYOUT = np.loadtxt(Path(__file__).with_name("layout.csv"), delimiter=",")
if LAYOUT.shape != (77, 2) or not np.isfinite(LAYOUT).all() or np.max(abs(LAYOUT)) > 1:
    raise ValueError("Invalid 77-point layout")
LAYOUT.setflags(write=False)
EPS_M = 0.00065
SPAN_M = {"panda": (0.016, 0.016), "insertion": (0.022, 0.0375)}


def positions(kind="panda"):
    """Physical x,y coordinates in metres relative to the centre of a pad."""
    return LAYOUT * (0.5 * np.asarray(SPAN_M[kind]))


def weights(xy, kind="panda"):
    xy = np.asarray(xy, dtype=np.float64)
    if xy.ndim != 2 or xy.shape[1] != 2 or not np.isfinite(xy).all():
        raise ValueError("Expected finite [contact,2] coordinates in metres")
    delta = xy[:, None, :] - positions(kind)[None, :, :]
    r2 = np.sum(delta * delta, axis=-1)
    # Stable ties by point number, including on a symmetry plane.
    nearest = np.argsort(r2, axis=1, kind="stable")[:, :3]
    w = 1.0 / (np.take_along_axis(r2, nearest, axis=1) + EPS_M**2)
    return nearest, w / w.sum(axis=1, keepdims=True)


def distribute(side, xy, force, kind="panda"):
    """Assign each signed local 3-vector to its nearest three points."""
    side = np.asarray(side)
    xyz = np.asarray(force, dtype=np.float64)
    out = np.zeros((2, 77, 3), dtype=np.float64)
    if side.ndim != 1 or not np.isin(side, (0, 1)).all():
        raise ValueError("Pad id must be 0 or 1")
    if not len(side):
        if np.size(xy) or xyz.size:
            raise ValueError("Unexpected data for empty frame")
        return out.astype("<f4")
    near, w = weights(xy, kind)
    if len(near) != len(side) or xyz.shape != (len(side), 3) or not np.isfinite(xyz).all():
        raise ValueError("One finite force per contact required")
    np.add.at(out, (side.astype(int)[:, None], near), xyz[:, None, :] * w[..., None])
    return out.astype("<f4")


@lru_cache(maxsize=1)
def insertion_weights():
    # Native collision boxes lie in local X,Z. The touch site is rotated:
    # its U,V,N axes are +X,-Z,+Y. Centre V on the physical patch.
    row, col = np.indices((32, 32))
    xy = np.column_stack(((col.ravel() + .5) / 32 - .5, .5 - (row.ravel() + .5) / 32))
    return weights(xy * SPAN_M["insertion"], "insertion")


def from_insertion(boxes):
    """A separate adaptation for M3L, using *physical box centres*, not angular bins."""
    values = np.asarray(boxes, dtype=np.float64)
    if values.shape != (2, 32, 32, 3) or not np.isfinite(values).all():
        raise ValueError("Expected two finite physical box grids")
    ix, w = insertion_weights()
    a = values.reshape(2, 1024, 3)
    s, j = np.nonzero(np.any(a, axis=-1))
    out = np.zeros((2, 77, 3), dtype=np.float64)
    np.add.at(out, (s[:, None], ix[j]), a[s, j, None, :] * w[j, :, None])
    return out.astype("<f4")


def describe_packet(packet, kind):
    layout = ("time," if packet["select"] != "latest" else "") + "side,point,axis"
    packet.update(format="skillbook77", layout=layout, fields=["Fx", "Fy", "Fz"],
                  sides=["L", "R"], units="N", source="Skillbook three-neighbour projection",
                  span_m=list(SPAN_M[kind]), kernel_length_m=EPS_M, neighbours=3,
                  axis_convention="x=U, y=V, z=positive compression",
                  point_order="kit/layout.csv (data row order, ignoring comments)",
                  coordinate_source=("contact midpoint" if kind == "panda" else "physical collision box centre"),
                  convention="Signed pad-local U, V, compressive N. Includes self contact on pad. No pressure calibration.")
    x = packet["value"]
    if x.shape[-3:] != (2, 77, 3) or x.dtype != np.float32 or not np.isfinite(x).all():
        raise ValueError("Bad three-axis tactile packet")
    return packet
