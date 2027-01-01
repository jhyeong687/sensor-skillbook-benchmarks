"""Legacy archive adapters only. For the benchmark see check_delivery.py. No environment construction, stepping or reset.

From the installed Bench-Kit, use its own Python environments, e.g.
  .venv/bin/python tests/check_packets.py panda ../Project-Page
  env-m3l/bin/python tests/check_packets.py insertion ../Project-Page
Supply ../docs instead when working in the public source tree.
"""
from collections import deque
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as Record
import numpy as np

from verify_gallery import read, grid, points, require, ROOT


def check(directory, kind):
    from kit.tactile import Buffer
    if kind == "panda":
        from kit.pad_plane import PadPlane
        from kit.bridge import Episode
        paths = [p for p in sorted(directory.glob("*.js")) if not p.stem.startswith("m3l_")]
        dt = .010
    elif kind == "insertion":
        sys.path.insert(0, str(ROOT / "extras"))
        from m3l_interface import Session
        paths = sorted(directory.glob("m3l_*.js"))
        dt = .022
    else:
        raise ValueError(kind)
    require(len(paths) == (34 if kind == "panda" else 3), "please supply a complete gallery")
    n_packets = 0
    for path in paths:
        scene = read(path)
        i = scene["focusTick"]
        source = scene.get("samples", scene)
        raw = grid(source).reshape(-1, 2, 32, 32, 3)
        xyz = points(scene, len(raw))
        stop = round(i * dt, 8)
        # Use only a pad message buffer. The live physics-based constructor,
        # collision solver, camera, robot commands and network are unused.
        if kind == "panda":
            buf = PadPlane.__new__(PadPlane)
            Buffer.__init__(buf, "replay", 32, 100., "physical")
            buf.flags = deque()
            bridge = Record(contract=False, observer=True, pad_plane=buf, r=Record(t=stop), p={},
                            logs=[{}], directory=None)
        else:
            buf = Buffer("replay", 32, 1. / dt, "physical")
            bridge = Record(tiles=buf, window=buf, id=1, mode="E", step=i, t=stop, done=False,
                            contract=False, finished=False, names=("feel_contact",), fmt="skillbook77", directory=None,
                            b=Record(get_proprio=lambda: np.zeros(0)))
        for j in range(max(0, i - 101), min(i + 2, len(raw))):
            t = round(j * dt, 8)
            buf.append(t, raw[j], xyz[j])
            if kind == "panda":
                flags = [bool(x) for x in source["flags"][j]]
                buf.flags.append((t, (flags[:2], flags[2:])))
        for fmt, src in (("skillbook77", xyz), ("pad_grid", raw)):
            for rule in ("latest", "all", "uniform", "peak", "event"):
                opts = dict(format=fmt, select=rule, window_ms=250, k=3)
                if kind == "panda":
                    bridge.touch_opts = opts
                    reply, arrays = Episode.reply(bridge, "observe", frame={"feel_contact": {"t_s": stop}})
                else:
                    reply, arrays = Session.handle(bridge, dict(op="observe", name="feel_contact", touch=opts))
                a = arrays["feel_contact"]
                meta = reply["sensors"]["feel_contact"]
                require(meta["format"] == fmt and meta["units"] == "N", "format or units")
                require(a.dtype == np.float32 and reply["raw_bytes"] == a.nbytes, "dtype or size")
                require(meta["shape"] == list(a.shape), "metadata shape")
                times = meta["sample_times_s"]
                require(all(stop - .25 < t <= stop for t in times), "sample beyond time window")
                require(times == sorted(set(times)), "order")
                indexes = [int(round(t / dt)) for t in times]
                if rule == "latest":
                    require(indexes == [i], "wrong latest index")
                    expected = src[i]
                else:
                    expected = src[indexes]
                np.testing.assert_array_equal(a, expected)
                if fmt == "skillbook77":
                    require(meta["fields"] == ["Fx", "Fy", "Fz"] and meta["sides"] == ["L", "R"],
                            "force axes or side order")
                    require(set(meta).isdisjoint({"names", "partner", "labels", "goal", "success", "hits"}),
                            "unexpected field")
                n_packets += 1
    print(kind, len(paths), "archived clips,", n_packets, "offline messages OK")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: check_packets.py {panda|insertion} [path to website directory]")
    pages = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT.parent / "docs"
    with tempfile.TemporaryDirectory() as local:
        os.environ["SKILLBOOK_WORK"] = local
        os.environ["MPLCONFIGDIR"] = local
        check(pages / "data/sync", sys.argv[1])
