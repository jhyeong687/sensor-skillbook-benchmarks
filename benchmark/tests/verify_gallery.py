"""Check published arrays without launching the physics engine or executing JS.

From benchmark/: python tests/verify_gallery.py ../docs
From the extracted kit: python tests/verify_gallery.py /path/to/Project-Page
Reads one stored recording at a time. NumPy is the only dependency.
"""
import base64
import gzip
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kit.skillbook_touch import LAYOUT, EPS_M, from_insertion, positions

TOL_N = 1e-4  # absolute, component by component, not a calibration tolerance


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(path, prefix=""):
    js = path.read_text(encoding="utf8").strip()
    require(js.startswith("window.ssRead(") and js.endswith(");"), path)
    name, payload = json.loads("[" + js[len("window.ssRead("):-2] + "]")
    require(name == prefix + path.stem, path)
    return json.loads(gzip.decompress(base64.b64decode(payload, validate=True)))


def array(blob, shape, dtype="<f4"):
    a = np.frombuffer(base64.b64decode(blob, validate=True), dtype=dtype).reshape(shape)
    require(np.isfinite(a).all(), "non-finite array")
    return a


def offsets(obj, length, rows):
    indexes = np.array(obj["ofs"])
    require(indexes.shape == (length + 1,) and indexes.dtype.kind in "iu"
            and indexes[0] == 0 and indexes[-1] == rows and np.all(np.diff(indexes) >= 0),
            "invalid offsets")
    return np.repeat(np.arange(length), np.diff(indexes))


def delta(a, b, what, tol=TOL_N):
    require(a.shape == b.shape, (what, a.shape, b.shape))
    diff = np.abs(a.astype(float) - b).max(initial=0.)
    require(diff <= tol, (what, diff, tol))
    return float(diff)


def grid(obj):
    n, c = obj["n"], obj["cells"]
    idx = array(c["cells"], (-1,), "<u2")
    forces = array(c["xyz"], (len(idx), 3))
    t = offsets(c, n, len(idx))
    require(np.all(idx < 2048) and np.unique(t * 2048 + idx).size == t.size,
            "duplicate or invalid grid cell")
    out = np.zeros((n, 2048, 3), dtype="<f4")
    out[t, idx] = forces
    return out.reshape(n, 2, 1024, 3)


def points(d, n):
    delta(np.asarray(d["sites"]), LAYOUT, "point layout", 1e-12)
    return array(d["xyz77"], (n, 2, 77, 3))


def totals(a):
    return a.sum(axis=2, dtype=np.float64)


def check_sources(d, out, raw):
    if d["profile"] == "m3l":
        recomputed = np.stack([from_insertion(a.reshape(2, 32, 32, 3)) for a in raw])
        return delta(recomputed, out, "insertion projection", 1e-6)
    # The public hit list stores float32, whereas original weights were computed
    # before rounding the coordinates. Validate nearest neighbours, weights,
    # and each signed contribution independently, allowing ties within 2 nm.
    h = d["hits"]
    rows = array(h["points"], (-1, 15)).astype(float)
    t = offsets(h, len(out), len(rows))
    side, xy, index = rows[:, 0].astype(int), rows[:, 1:3] * .008, rows[:, 4:7].astype(int)
    w, force = rows[:, 7:10], rows[:, 10:13]
    require(np.isin(side, (0, 1)).all() and np.isin(rows[:, 14], (0, 1)).all(), "bad side or flag")
    require(((index >= 0) & (index < 77)).all() and (np.diff(np.sort(index), axis=1) > 0).all(),
            "bad neighbourhood")
    distance = np.linalg.norm(positions()[None, :, :] - xy[:, None, :], axis=-1)
    chosen = np.take_along_axis(distance, index, axis=1)
    delta(np.sort(chosen, axis=1), np.sort(distance, axis=1)[:, :3], "nearest sites", 2e-9)
    expected = 1. / (chosen ** 2 + EPS_M ** 2)
    delta(w, expected / expected.sum(axis=1, keepdims=True), "weights", 2e-6)
    delta(w.sum(axis=1), np.ones(len(w)), "sum of weights", 1e-7)
    reconstructed = np.zeros_like(out, dtype=float)
    np.add.at(reconstructed, (t[:, None], side[:, None], index), w[..., None] * force[:, None, :])
    return delta(reconstructed, out, "signed site contributions")


def check_arrows(d, a):
    obj = d["arrows"]
    r = array(obj["segments"], (-1, 15))
    t = offsets(obj, d["n"], len(r))
    xy = r[:, 3:].reshape(-1, 4)
    visible = (xy[:, :2] >= 0).all(axis=1) & (xy[:, :2] <= 1).all(axis=1)
    require((visible | (xy == -9).all(axis=1)).all(), "bad projected anchor")
    pad = r[:, 0] < 2
    for site in (False, True):
        sel = pad & ((r[:, 1] >= 0) == site)
        when, side = t[sel], r[sel, 0].astype(int)
        if site:
            idx = r[sel, 1].astype(int)
            vectors = a[when, side, idx].astype(float)
            require(len(vectors) == np.any(a != 0, axis=-1).sum(), "missing site arrows")
            keys = (when * 2 + side) * 77 + idx
            require(len(np.unique(keys)) == len(keys), "repeated site arrow")
        else:
            vectors = totals(a)[when, side]
        delta(np.linalg.norm(vectors, axis=1), r[sel, 2], "arrow magnitude")
    return len(r)


def verify(home):
    audit = json.loads((home / "readings/contact-clocks.json").read_text())
    reports = {item["scene"]: item for item in audit["scenes"]}
    expected = {f"{row['code']}_{num:02}" for row in json.loads((ROOT / "catalog.json").read_text())
                if row["code"] for num in row["available_demos"]}
    synced = sorted((home / "data/sync").glob("*.js"))
    movies = sorted((home / "data/actual").glob("*.js"))
    require({p.stem for p in movies} == expected and len(expected) == 150, "task list")
    require({p.stem for p in synced} == set(reports) and len(synced) == 37, "viewer list")
    frames = samples = arrows = estimated = other_samples = 0
    worst_grid = worst_sites = worst_face = 0.
    for path in synced:
        d = read(path)
        info = reports[path.stem]
        n = d.get("samples", d)["n"]
        s = 1 if d["profile"] == "m3l" else 5
        require(n == (d["n"] - 1) * s + 1 == info["samples"], (path, "clock"))
        require(len(d["events"]) == len(d["pages"]) == d["n"] == info["frames"], "frame count")
        require(abs(1000 * d["dt"] / s - info["dt_ms"]) < 1e-6, "clock step")
        array(d["heat"], (d["n"], 24, 32), "<i2")
        array(d["audio"], ((d["n"] - 1) * round(1000*d["dt"]), 2), "<i2")
        a = points(d, n)
        raw = grid(d.get("samples", d))
        worst_grid = max(worst_grid, delta(totals(a), totals(raw), path))
        worst_sites = max(worst_sites, check_sources(d, a, raw))
        focus = info["focus_tick"]
        require(focus == d["focusTick"] and d["focus"] == focus // s, (path, "focus"))
        delta(totals(a)[focus], np.asarray(info["force_at_focus_N"]), "focus values")
        require(np.any(a[focus], axis=-1).sum(axis=1).tolist() == info["active77_at_focus"],
                "focus count")
        arrows += check_arrows(d, a[::s])
        frames += d["n"]
        samples += n
        if d["profile"] != "stock":
            continue
        code = d["code"]
        if code + "_00" in expected:
            same = read(home / "data/actual" / (code + "_00.js"), "pad_")
            delta(a, points(same, n), "cross-page array", 0.)
        face = home / "data/patch" / (code + ".js")
        if face.exists():
            view = read(face, "patch_")
            valid = np.array(view["covered"]) == 0
            estimate = grid(view)
            require(valid.shape == (n, 2) and not estimate[~valid].any(), "invalid patch shown")
            worst_face = max(worst_face, delta(totals(estimate)[valid], totals(raw)[valid], face))
            estimated += 1
    for path in movies:
        d = read(path, "pad_")
        worst_grid = max(worst_grid, delta(totals(points(d, d["n"])), totals(grid(d)), path))
        other_samples += d["n"]
    require(estimated == 12, "surface archive")
    return dict(sync_files=len(synced), video_frames=frames, tactile_samples=samples,
                arrow_records=arrows, valid_scene_patch_files=estimated, task_files=len(movies),
                task_samples_with_overlap=other_samples, tolerance_N=TOL_N,
                max_pad_axis_delta_grid_N=worst_grid, max_site_axis_delta_reconstructed_N=worst_sites,
                max_pad_axis_delta_eligible_patch_N=worst_face)


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "docs"
    if not (folder / "data/sync").is_dir():
        raise SystemExit("Supply the docs/ or Project-Page/ directory as the first argument.")
    print(json.dumps(verify(folder), indent=2))
