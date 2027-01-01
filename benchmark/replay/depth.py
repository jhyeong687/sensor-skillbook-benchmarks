"""Verify wrist depth on the six released renderings without starting MuJoCo.

The old near cutoff is applied to unrounded metric Z. At the few pixels where a
rounded millimetre cannot resolve that decision we store the original float32.
The ID classes, rays and contact flags are audit-only and never enter an episode.
"""
from pathlib import Path
import argparse
import base64
import gzip
import csv
import hashlib
import io
import json

import numpy as np

from check import K, BASE, read, sha

ROOT = K / 'reference/depth'
SHAPE = (288, 384)


def valid_at(depth, edge, z_m, lower):
    mask = depth >= lower
    mask.ravel()[edge] = (z_m >= lower / 1000.) & (z_m <= 2.)
    return mask


def counts(mask):
    return np.count_nonzero(mask, axis=(1, 2))


def verify_inspector(pages, geo, code, depth, other, old):
    name = code if geo == 'compliant' else geo+'_'+code
    src = (pages/'data/depth'/(name+'.js')).read_text().strip()
    prefix = 'window.wristPixels('
    assert src.startswith(prefix) and src.endswith(');')
    obj = json.loads(src[len(prefix):-2])
    assert obj['scene']==code and obj['geometry']==geo
    assert obj['count']==len(obj['frames'])==len(depth)
    for i, blob in enumerate(obj['frames']):
        data = gzip.decompress(base64.b64decode(blob, validate=True))
        raw = np.frombuffer(data, dtype='<u2').reshape(SHAPE)
        assert np.array_equal(raw & 0x3fff, depth[i])
        assert np.array_equal((raw & 0x4000) > 0, other[i])
        assert np.array_equal((raw & 0x8000) > 0, old[i])
    for i, label, u, v in obj['poses']:
        assert label and 0 <= i < len(depth) and 0 <= u < SHAPE[1] and 0 <= v < SHAPE[0]


def check_one(info, pages=None):
    code, geo = info['code'], info['geometry']
    path = ROOT / (geo+'_'+code+'.npz')
    assert path.name == info['file']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == info['sha256']
    with np.load(path, allow_pickle=False) as data:
        d, kind, t = data['depth_mm'], data['kind'], data['time_s']
        edge, z_m = data['edge_index'], data['edge_m']
        uv, rays, raw = data['uv'], data['ray_m'], data['z_sample_m']
        same, patch, touch = data['same_geom'], data['patch_m'], data['touch']
        assert float(data['vfov']) == 75. and data['optical_clip_m'][0] < .04 < 2. < data['optical_clip_m'][1]
    n = info['frames']
    assert d.shape == (n, *SHAPE) and d.dtype == np.dtype('<u2')
    assert d.shape == kind.shape and 1 <= kind.min() <= kind.max() <= 5
    assert n == (235 if code == 'Heat' else 515)
    np.testing.assert_allclose(t, np.arange(n)/20., atol=1e-8, rtol=0)
    assert sha(d) == info['depth_sha']
    assert np.array_equal(edge, np.flatnonzero((d == 40) | (d == 70) | (d == 195) | (d == 2000)))
    assert np.array_equal(np.rint(z_m * 1000), d.ravel()[edge])
    assert (d <= 2000).all()
    now = valid_at(d, edge, z_m, 40)
    other = valid_at(d, edge, z_m, 70)
    old = valid_at(d, edge, z_m, 195)
    assert np.array_equal(now, d > 0)
    assert np.all(~old | other) and np.all(~other | now)
    assert sha(np.where(old, d, 0).astype('<u2')) == info['old_depth_sha']
    assert np.all(now)  # Regression fixture only. The live API also accepts zero.
    if pages:
        verify_inspector(pages, geo, code, d, other, old)
    target, second = kind == 2, kind == 3
    assert touch.shape == (n, 3)
    assert uv.shape == (432, 2) and np.array_equal(uv, [(i,j) for j in range(8,288,16) for i in range(8,384,16)])
    u, v = uv.T
    samples = d[:, v, u]
    assert raw.shape == rays.shape == same.shape == (n, 432)
    assert np.isfinite(rays).all() and (rays > 0).all()
    assert np.array_equal(samples, np.rint(raw*1000))
    raw_error = abs((raw-rays)*1000)
    sensor_error = abs(samples-rays*1000)
    assert np.percentile(sensor_error, 99) <= .51
    outliers = np.argwhere(raw_error > 1.)
    assert patch.shape == (len(outliers), 3, 3)
    worst = np.unravel_index(np.argmax(raw_error), raw.shape)
    assert len(outliers) == 0 or np.array_equal(patch[:, 1, 1], raw[tuple(outliers.T)])
    columns = dict(valid_195=counts(old), valid_70=counts(other), valid_40=counts(now),
                   external=counts(kind > 1), external_40=counts(now & (kind > 1)),
                   target=counts(target), target_195=counts(old & target),
                   target_70=counts(other & target), target_40=counts(now & target),
                   secondary=counts(second), secondary_40=counts(now & second))
    rows = []
    for i, time in enumerate(t):
        rows.append(dict(geometry=geo, scene=code, frame=i, seconds=f'{time:.2f}',
                         **{k: int(a[i]) for k,a in columns.items()},
                         **{k: int(touch[i,j]) if geo=='compliant' else ''
                            for j,k in enumerate(['pad_target', 'hand_target', 'hand_secondary'])}))
    contacts = {}
    if geo == 'compliant':
        for i, name in enumerate(('pad_target', 'hand_target', 'hand_secondary')):
            flag = touch[:, i]
            visible = columns['secondary_40' if i == 2 else 'target_40']
            contacts[name] = dict(frames=int(flag.sum()), with_depth=int((flag & (visible > 0)).sum()),
                                  min_pixels=int(visible[flag].min()) if flag.any() else None,
                                  previously_empty_frames=int((flag & (columns['valid_195'] == 0)).sum()))
            assert np.all(visible[flag] > 0)
    result = dict(scene=code, geometry=geo, frames=n,
                  no_depth_before=int((columns['valid_195'] == 0).sum()),
                  no_depth_after=int((columns['valid_40'] == 0).sum()),
                  valid_before=int(old.sum()), valid_after=int(now.sum()),
                  new_pixels=int((now & ~old).sum()),
                  target_visible_frames=int((columns['target'] > 0).sum()),
                  target_out_of_view=np.flatnonzero(columns['target'] == 0).tolist(),
                  target_pixels=int(target.sum()), target_lost_195=int((~old & target).sum()),
                  target_lost_70=int((~other & target).sum()), target_lost_40=int((~now & target).sum()),
                  target_min_mm=round(info['goal_min_mm'], 3),
                  frame_min_mm=round(info['min_mm'], 3), frame_max_mm=round(info['max_mm'], 3),
                  exposure_at_contact=contacts,
                  independent_rays=dict(count=int(rays.size), geom_id_differences=int((~same).sum()),
                      raw_gt_1mm=len(outliers), raw_p99_mm=round(float(np.percentile(raw_error,99)),6),
                      raw_max_mm=round(float(raw_error[worst]),5), max_frame=int(worst[0]),
                      max_pixel=uv[worst[1]].tolist(),
                      sensor_gt_1mm=int((sensor_error > 1.).sum()),
                      sensor_p99_mm=round(float(np.percentile(sensor_error,99)),5),
                      sensor_max_mm=round(float(sensor_error.max()),5)))
    return result, rows


def output(path, payload, write):
    if write:
        path.write_text(payload, encoding='utf8')
    elif path.read_text(encoding='utf8') != payload:
        raise ValueError('Depth audit differs from '+path.name)


def verify(pages=None, write=False):
    records = read(ROOT/'manifest.json')
    cfg = read(K/'benchmark.json')
    assert [(a['geometry'],a['code']) for a in records] == [
        (g,k) for g in ('compliant','stock','fitted') for k in ('Heat','lab')]
    evidence = read(BASE/'manifest.json')
    ref = {a['key']: a for a in evidence}
    results, frames = [], []
    for item in records:
        code, geo = item['code'], item['geometry']
        assert cfg['profiles'][code]['depth_mm'] == [40,2000]
        orig = ref[item['key']]
        for k in ('initial_sha', 'action_sha', 'state_sha', 'tactile_sha') if geo == 'compliant' else ('initial_sha','action_sha'):
            assert orig[k] == item[k]
        summary, rows = check_one(item, pages)
        frames += rows
        results.append(summary)
        if pages:
            from web import unpack
            f = pages / ('data/replay' if geo == 'compliant' else 'data/readouts')
            clip = unpack(f / (('stock_' if geo=='stock' else '')+code+'.js'), comparison=geo!='compliant')
            assert clip['geometry'] == geo and clip['depthRangeMM'] == [40,2000]
            assert clip['depthPixels'] == [r['valid_40'] for r in rows]
    assert len(frames) == 2250
    csv_data = io.StringIO()
    writer = csv.DictWriter(csv_data, fieldnames=list(frames[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(frames)
    for filename, payload in [('frames.csv', csv_data.getvalue()),
                              ('summary.json', json.dumps(results, indent=2, allow_nan=False)+'\n')]:
        output(ROOT/filename, payload, write)
        if pages:
            output(pages/'readings/depth'/filename, payload, write)
    print(f"{len(records)} clips, {len(frames)} frames, {sum(x['no_depth_before'] for x in results)} to "
          f"{sum(x['no_depth_after'] for x in results)} empty. Previous valid pixels reproduced exactly.")
    return results


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use Python with assertions enabled')
    parser = argparse.ArgumentParser()
    parser.add_argument('--pages', type=Path)
    parser.add_argument('--write', action='store_true', help='Refresh the frame table and summary')
    args = parser.parse_args()
    verify(args.pages, args.write)
