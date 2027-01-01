"""Verify wrist depth on the six released renderings without starting MuJoCo.

The old near cutoff is applied to unrounded metric Z. At the few pixels where a
rounded millimetre cannot resolve that decision we store the original float64. The separate 5.2 depth archive is recoverable from
the sparse list of changed values. --all-pixels in depth_render.py recomputes rays.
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


def verify_cases(pages, code, d, previous, uv, rays, peak):
    """Audit the intervention at all eight sparse discrepancies and both full maxima."""
    cases = read(ROOT/'cases.json')
    assert len(cases) == 10
    if pages:
        assert cases == read(pages/'readings/depth/cases.json')
        text = (pages/'data/depth/cases.js').read_text().strip()
        assert text.startswith('window.wristCases=') and text.endswith(';')
        views = json.loads(text[len('window.wristCases='):-1])
        assert len(views)==len(cases)
    u, v = uv.T
    sparse = np.argwhere(abs(previous[:,v,u] - rays*1000)>1.)
    expected = {(i, u[k], v[k]): rays[i,k]*1000 for i,k in sparse}
    seen = set()
    maxima = 0
    for n, case in enumerate(cases):
        if case['scene'] != code:
            continue
        i,x,y = case['frame'],case['x'],case['y']
        assert case['current_mm']==d[i,y,x] and case['previous_mm']==previous[i,y,x]
        assert case['matches_52'] and round(case['front']['mm'])==previous[i,y,x]
        if case['selection']=='grid':
            assert (i,x,y) not in seen
            seen.add((i,x,y))
            ref = expected[i,x,y]
        else:
            assert case['selection']=='full_max' and (i,x,y)==peak[:3]
            maxima += 1
            ref = peak[3]
        assert abs(case['ray_mm']-ref)<1e-6
        assert abs(case['detail_both']['mm']-ref)<.001 and case['detail_both']['geom']==case['ray_geom']
        if case['cause']=='backface':
            assert abs(case['detail_front']['mm']-ref)>1 and abs(case['both']['mm']-ref)<.1
        else:
            assert case['cause']=='edge'
            assert abs(case['front']['mm']-case['both']['mm'])<.001
            assert abs(case['detail_front']['mm']-ref)<.001
        if pages:
            card = views[n]
            assert all(card[k]==v for k,v in case.items())
            for key,source in (('now',d),('prior',previous)):
                crop = np.frombuffer(base64.b64decode(card[key], validate=True),dtype='<u2')
                assert np.array_equal(crop.reshape(13,13), source[i, y-6:y+7, x-6:x+7])
    assert len(seen)==len(expected) and maxima==1



def check_one(info, pages=None):
    code, geo = info['code'], info['geometry']
    path = ROOT / (geo+'_'+code+'.npz')
    assert path.name == info['file']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == info['sha256']
    with np.load(path, allow_pickle=False) as data:
        d, kind, t = data['depth_mm'], data['kind'], data['time_s']
        edge, z_m = data['edge_index'], data['edge_m']
        uv, rays, raw = data['uv'], data['ray_m'], data['z_sample_m']
        same, touch = data['same_geom'], data['touch']
        changes, before = data['changed_index'], data['previous_mm']
        changed_rays, stats = data['changed_ray_m'], data['full_stats']
        frame_hashes = data['full_ray_mm_sha']
        previous_sample = data['previous_sample_m']
        assert float(data['vfov']) == 75. and data['optical_clip_m'][0] < .04 < 2. < data['optical_clip_m'][1]
    n = info['frames']
    assert d.shape == (n, *SHAPE) and d.dtype == np.dtype('<u2')
    assert d.shape == kind.shape and 1 <= kind.min() <= kind.max() <= 5
    assert n == (235 if code == 'Heat' else 515)
    np.testing.assert_allclose(t, np.arange(n)/20., atol=1e-8, rtol=0)
    assert info['coverage'] == 'pixel_center_two_sided'
    assert sha(d) == info['depth_sha'] == info['audit_mm_sha']
    assert stats.shape == (n, 5) and np.isfinite(stats).all()
    assert np.all((stats >= 0)) and stats[:,2].max() <= .5
    assert stats[:,3].max() < 1e-6 and np.all(stats[:,4] == 0)
    assert frame_hashes.shape == (n,)
    for row, ref in zip(d,frame_hashes):
        assert sha(row) == ref.decode('ascii')
    assert changes.shape == before.shape == changed_rays.shape
    assert 0 <= changes[0] and changes[-1] < d.size and np.all(np.diff(changes) > 0)
    previous = d.copy()
    previous.ravel()[changes] = before
    assert sha(previous) == info['archived_52_sha']
    changed = d.ravel()[changes]
    assert np.all(before != changed)
    np.testing.assert_array_equal(np.rint(changed_rays * 1000), changed)
    old_dev = np.abs(before - changed_rays * 1000)
    frame_no, px = np.divmod(changes, SHAPE[0]*SHAPE[1])
    bad = np.flatnonzero(old_dev > 1.)
    before_count = np.bincount(frame_no[bad], minlength=n)
    assert np.array_equal(before_count, stats[:,0])
    assert abs(old_dev.max() - stats[:,1].max()) < 1e-8
    worst_index = int(old_dev.argmax())
    outlier_rows = [dict(geometry=geo, scene=code, frame=int(frame_no[j]),
                         seconds=f'{frame_no[j]/20:.2f}', x=int(px[j]%SHAPE[1]), y=int(px[j]//SHAPE[1]),
                         depth_52_mm=int(before[j]), depth_53_mm=int(changed[j]),
                         ray_mm=f'{1000*changed_rays[j]:.9f}', previous_error_mm=f'{old_dev[j]:.9f}',
                         error_mm=f'{abs(changed[j] - 1000*changed_rays[j]):.9f}') for j in bad]
    assert np.array_equal(edge, np.flatnonzero((d == 40) | (d == 70) | (d == 195) | (d == 2000)))
    assert np.array_equal(np.rint(z_m * 1000), d.ravel()[edge])
    assert (d <= 2000).all()
    now = valid_at(d, edge, z_m, 40)
    other = valid_at(d, edge, z_m, 70)
    old = valid_at(d, edge, z_m, 195)
    assert np.array_equal(now, d > 0)
    assert np.all(~old | other) and np.all(~other | now)
    assert sha(np.where(old, d, 0).astype('<u2')) == info['range195_sha']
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
    assert sensor_error.max() <= .5 and raw_error.max() < 1e-6 and same.all()
    assert np.array_equal(previous[:,v,u], np.rint(previous_sample*1000))
    if geo=='compliant':
        peak_frame, peak_px = divmod(int(changes[worst_index]), SHAPE[0]*SHAPE[1])
        peak_y, peak_x = divmod(peak_px, SHAPE[1])
        verify_cases(pages, code, d, previous, uv, rays,
                     (peak_frame, peak_x, peak_y, 1000*changed_rays[worst_index]))
    # At unchanged positions where the integer depth is identical, the
    # independent per-frame rounded-ray hashes bound the error by half a mm.
    post_bad = np.flatnonzero(np.abs(changed-1000*changed_rays)>1.)
    after_count = np.bincount(frame_no[post_bad], minlength=n)
    prior_sample_count = int(np.count_nonzero(abs(previous[:,v,u]-rays*1000)>1.))
    outliers = np.argwhere(raw_error > 1.)
    worst = np.unravel_index(np.argmax(sensor_error), raw.shape)
    columns = dict(valid_195=counts(old), valid_70=counts(other), valid_40=counts(now),
                   external=counts(kind > 1), external_40=counts(now & (kind > 1)),
                   target=counts(target), target_195=counts(old & target),
                   target_70=counts(other & target), target_40=counts(now & target),
                   secondary=counts(second), secondary_40=counts(now & second))
    rows = []
    for i, time in enumerate(t):
        rows.append(dict(geometry=geo, scene=code, frame=i, seconds=f'{time:.2f}',
                         depth_52_gt_1mm=int(stats[i,0]), depth_53_gt_1mm=int(after_count[i]),
                         depth_52_max_error_mm=f'{stats[i,1]:.9f}', depth_53_max_error_mm=f'{stats[i,2]:.9f}',
                         ray_mm_sha256=frame_hashes[i].decode('ascii'),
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
                  all_pixels=dict(count=int(d.size), depth_52_gt_1mm=len(bad), depth_53_gt_1mm=len(post_bad),
                      changed=int(changes.size), previous_max_mm=round(float(old_dev.max()),9),
                      worst_previous_frame=int(frame_no[worst_index]),
                      worst_previous_pixel=[int(px[worst_index]%SHAPE[1]),int(px[worst_index]//SHAPE[1])],
                      sensor_max_mm=round(float(stats[:,2].max()),12),
                      raw_max_mm=float(stats[:,3].max()), rounded_differences=int(stats[:,4].max()),
                      sha256_mm=info['audit_mm_sha']),
                  independent_rays=dict(count=int(rays.size), previous_gt_1mm=prior_sample_count, geom_id_differences=int((~same).sum()),
                      raw_gt_1mm=len(outliers), raw_p99_mm=round(float(np.percentile(raw_error,99)),6),
                      raw_max_mm=float(raw_error.max()), max_frame=int(worst[0]),
                      max_pixel=uv[worst[1]].tolist(),
                      sensor_gt_1mm=int((sensor_error > 1.).sum()),
                      sensor_p99_mm=round(float(np.percentile(sensor_error,99)),5),
                      sensor_max_mm=round(float(sensor_error.max()),5)))
    return result, rows, outlier_rows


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
    results, frames, outliers = [], [], []
    for item in records:
        code, geo = item['code'], item['geometry']
        assert cfg['profiles'][code]['depth_mm'] == [40,2000]
        orig = ref[item['key']]
        for k in ('initial_sha', 'action_sha', 'state_sha', 'tactile_sha') if geo == 'compliant' else ('initial_sha','action_sha'):
            assert orig[k] == item[k]
        assert cfg['profiles'][code]['depth_method'] == 'pixel_center_two_sided'
        summary, rows, events = check_one(item, pages)
        outliers.extend(events)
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
    audit_csv = io.StringIO()
    writer = csv.DictWriter(audit_csv, fieldnames=list(outliers[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(outliers)
    assert len(outliers) == 7340
    assert sum(r['all_pixels']['count'] for r in results)==248832000
    assert sum(r['independent_rays']['previous_gt_1mm'] for r in results[:2]) == 8
    for filename, payload in [('frames.csv', csv_data.getvalue()), ('outliers.csv', audit_csv.getvalue()),
                              ('summary.json', json.dumps(results, indent=2, allow_nan=False)+'\n')]:
        output(ROOT/filename, payload, write)
        if pages:
            output(pages/'readings/depth'/filename, payload, write)
    verified = sum(r['all_pixels']['count'] for r in results)
    failed = sum(r['all_pixels']['depth_53_gt_1mm'] for r in results)
    print(f"{len(records)} clips, {len(frames)} frames, {sum(x['no_depth_before'] for x in results)} to "
          f"{sum(x['no_depth_after'] for x in results)} empty at 195 vs 40 mm. "
          f"{len(outliers)} to {failed} deviations above 1 mm. All {verified:,} integer depths match archived ray digests.")
    return results


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use Python with assertions enabled')
    parser = argparse.ArgumentParser()
    parser.add_argument('--pages', type=Path)
    parser.add_argument('--write', action='store_true', help='Refresh the frame table and summary')
    args = parser.parse_args()
    verify(args.pages, args.write)
