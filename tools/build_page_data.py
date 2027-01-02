"""Build the offline homepage examples from archived files and the public contract.

Use python3 tools/build_page_data.py --check after a kit change. No MuJoCo,
simulation reset, policy calls or network. Only Python's standard library is used.
"""
import argparse
import base64
import csv
import gzip
import json
import math
from pathlib import Path
import re
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs"
sys.path.insert(0, str(ROOT / "benchmark"))
sys.dont_write_bytecode = True
from skillbook import describe, list_tasks


def packet(task, resolution=None):
    spec = describe(task, mode="B", resolution=resolution)
    channels = []
    for name, item in spec["channels"].items():
        shape = item["shape"]
        if isinstance(shape, str):
            key = shape
            shape = spec
            for part in key.split("."):
                shape = shape[part]
        n = math.prod(shape) * {"float32": 4, "uint8": 1, "uint16": 2, "int16": 2}[item["dtype"]]
        channels.append(dict(id=name, shape=shape, dtype=item["dtype"], bytes=n))
    assert len(channels) == 7
    return dict(channels=channels, fixed=spec["fixed"], ms=round(spec["profile"]["control_dt_s"] * 1000))


def camera_example():
    # This is visibility in archived 128-square segmentation masks, not a policy score.
    views = json.loads((ROOT/"benchmark/reference/setup/views.json").read_text(encoding="utf-8"))
    rows = [r for r in views if r["split"] == "verification" and r["code"] == "O2"]
    assert sorted(r["demo"] for r in rows) == [2, 12, 27, 42]
    values = [sample[r["columns"].index("high_left")] for r in rows for sample in r["pixels"]]
    assert len(values) == 44 and median(values) == 14
    return {"frames": len(values), "pixels": int(median(values))}


def saved(name):
    return json.loads((DOC / "data" / name).read_text(encoding="utf-8").strip().split("=", 1)[1].rstrip(";"))


def paired():
    # These are an archived matched starting view, separate from the movement clip.
    record = saved("heat.js")
    pair = {k: record[k] for k in ("hot", "pixel", "rgb_centers", "roi")}
    assert len(pair["hot"]) == 3
    for frame, regions in zip(pair["hot"], pair["roi"]):
        assert len(frame) == 32 * 24
        for (u, v), value in zip(pair["pixel"], regions):
            local = [a / 10 for i, a in enumerate(frame)
                     if (i % 32 + .5 - u)**2 + (i // 32 + .5 - v)**2 <= 1.6**2]
            assert abs(median(local) - value) < 0.005
    return pair


def catalogue():
    with (DOC / "readings/replay/records.csv").open(encoding="utf-8") as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    assert len(rows) == 270
    views = {(suite, key): stem for suite, group in saved("stock.js").items()
             for key, stem, _ in group}
    entries = list_tasks()
    assert len(entries) == 130 and sum(len(e["available_demos"]) for e in entries) == 265
    assert sum(e["role"] == "core" for e in entries) == 12
    assert sum(e["role"] == "position_control" for e in entries) == 3
    tasks = []
    for t in entries:
        assert all(f'task_{t["id"]:03d}_demo_{i:02d}' in rows for i in t["available_demos"])
        assert len(tasks) == t["id"]
        thumb = "views/tasks/" + views[t["suite"], t["task"]] + ".webp"
        assert (DOC / thumb).is_file()
        tasks.append({"thumb": thumb, **{k: t[k] for k in ("id", "suite", "task", "title", "role", "code")},
                      "demos": t["available_demos"], "clips": []})
    clips = sorted((DOC / "data/replay").glob("*.js"))
    assert len(clips) == 27
    for path in clips:
        k, blob = json.loads("[" + path.read_text(encoding="utf-8").strip().split("(", 1)[1][:-2] + "]")
        rec = json.loads(gzip.decompress(base64.b64decode(blob)))
        assert k == "live_" + path.stem and rec["code"] == path.stem and rec["source"] in rows
        assert (DOC / "media/replay" / rec["video"]).is_file()
        parts = re.fullmatch(r"task_(\d+)_demo_(\d+)", rec["source"])
        if parts:
            ix, demo = map(int, parts.groups())
            assert demo in tasks[ix]["demos"]
            tasks[ix]["clips"].append([path.stem, demo])
    assert sum(map(lambda t: len(t["clips"]), tasks)) == 22
    return tasks


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    opt = p.parse_args()
    profile = packet("Heat")
    pulse = saved("replay-windows.js")["L2"]
    assert len(pulse["force_N"]) == 26 and pulse["start"] == 2250 and pulse["tick"] == 2267
    primary, comparison = packet("93"), packet("93", 128)
    assert primary["channels"][4:] == comparison["channels"][4:]
    assert [sum(c["bytes"] for c in p["channels"]) for p in (primary, comparison)] == [794168, 253496]
    data = {"packets": {"R93": primary, "R93_128": comparison, "Heat": profile},
            "cameraExample": camera_example(), "paired": paired(),
            "pulse": {k: pulse[k] for k in ("start", "tick", "force_N", "side")}}
    tasks = catalogue()
    paired_keys = {"S1", "S2", "O1", "O2", "G1", "G2", "L1", "L2"}
    data["origin"] = {}
    for t in tasks:
        code = t["code"]
        if code not in paired_keys:
            continue
        text = (DOC / "data/readouts" / f"stock_{code}.js").read_text(encoding="utf-8").strip()
        _, blob = json.loads("[" + text.split("(", 1)[1][:-2] + "]")
        rec = json.loads(gzip.decompress(base64.b64decode(blob)))
        assert rec["geometry"] == "stock" and rec["code"] == code
        assert (DOC / "media/sync" / rec["video"]).is_file()
        data["origin"][code] = dict(suite=t["suite"], task=t["task"], thumb=t["thumb"], video=rec["video"])
    assert set(data["origin"]) == paired_keys
    for name in ("benchmark.json", "kit/rig.json"):
        src = ROOT / "benchmark" / name
        dest = DOC / "readings" / src.name
        if opt.check:
            if dest.read_bytes() != src.read_bytes():
                raise SystemExit(f"Rebuild {dest.name}")
        else:
            dest.write_bytes(src.read_bytes())
    for name, key, obj in (("overview", "SensingExamples", data),
                           ("catalog", "SkillbookCatalog", tasks)):
        path = DOC / "data" / (name + ".js")
        payload = "window." + key + "=" + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + ";\n"
        if opt.check:
            if path.read_text(encoding="utf-8") != payload:
                raise SystemExit(f"Rebuild {path.name}")
        else:
            path.write_text(payload, encoding="utf-8")
        print(path.name, len(payload.encode("utf-8")), "bytes")


if __name__ == "__main__":
    main()
