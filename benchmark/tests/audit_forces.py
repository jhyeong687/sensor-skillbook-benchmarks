"""Static readout audit on saved records only. No simulator import, no actions."""
import json
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kit.contact_readout import medoid_index


def summarize(group):
    x = np.concatenate(group).astype(np.float64)
    if not np.isfinite(x).all():
        raise ValueError('Nonfinite force')
    joint = medoid_index(x)
    magnitudes = np.linalg.norm(x, axis=-1).max(axis=-1)
    selected = magnitudes[np.arange(len(x)), joint]
    # 100 N is a reporting threshold. It is absent from the readout.
    one = (magnitudes > 100).sum(axis=1) == 1
    latest = magnitudes[:, -1]
    # How often does the representative hide a brief, possibly genuine load?
    # Design diagnostics only. No detection threshold enters any observation.
    sensitivity = {}
    for threshold in (0.1, 1., 10., 50., 100., 200.):
        num = (magnitudes > threshold).sum(axis=1)
        sensitivity[format(threshold, 'g')] = {
            'windows_by_num_exceeding_samples_0_to_5': np.bincount(num, minlength=6).tolist(),
            'retained_by_latest': np.bincount(num[latest > threshold], minlength=6).tolist(),
            'retained_by_medoid': np.bincount(num[selected > threshold], minlength=6).tolist()
        }
    return dict(thresholds_N=sensitivity, control_windows=len(x), latest_over_100_N=int((latest > 100).sum()),
                selected_over_100_N=int((selected > 100).sum()),
                exactly_one_over_100_N=int(one.sum()),
                latest_of_those_over_100_N=int((latest[one] > 100).sum()),
                selected_of_those_over_100_N=int((selected[one] > 100).sum()),
                latest_max_N=float(latest.max()), selected_max_N=float(selected.max()),
                delay_0_10_20_30_40_ms=np.bincount(4-joint, minlength=5).tolist())


def check(path):
    ids = {r['id'] for r in json.loads((ROOT/'catalog.json').read_text()) if r['code']}
    result = {}
    with np.load(path, allow_pickle=False) as z:
        records = z['record_id'].tolist()
        offsets = z['offsets']
        expected = {f"task_{r['id']:03d}_demo_{j:02d}" for r in json.loads((ROOT/'catalog.json').read_text())
                    for j in (range(0,50,5) if r['code'] else [0])}
        assert len(records) == len(set(records)) == 265 and set(records) == expected
        assert len(offsets) == len(records)+1 and offsets[0] == 0
        assert (np.diff(offsets) > 1).all() and (np.diff(offsets) % 5 == 1).all()
        for name, count in [('link_force_N',3), ('pad_force_N',2)]:
            a = z[name]
            assert a.shape == (offsets[-1], count, 3) and a.dtype == np.dtype('<f4')
            chunks = []
            panel = []
            for i, rec in enumerate(records):
                # Exclude reset sample, then partition into nonoverlapping (t-50ms, t].
                rows = a[offsets[i]+1:offsets[i+1]].reshape(-1,5,count,3)
                chunks.append(rows)
                if int(rec.split('_')[1]) in ids:
                    panel.append(rows)
            assert len(panel) == 150
            result[name] = dict(all_265=summarize(chunks), panel_150=summarize(panel))
    return result


if __name__ == '__main__':
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT/'reference/setup/force-audit.npz'
    print(json.dumps(check(data), indent=2))
