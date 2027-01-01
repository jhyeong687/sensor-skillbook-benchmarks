"""Recompute the published descriptive counts from saved observations. NumPy only."""
from pathlib import Path
import csv
import json
import sys
import numpy as np

from audit_forces import check as audit, ROOT
from kit.contact_readout import medoid_index

DATA = ROOT / 'reference/setup'


def csv_rows(name):
    with (DATA / name).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def check_contacts():
    counts = {}
    with np.load(DATA / 'regions.npz', allow_pickle=False) as z:
        mask = z['any_hit_by_region']
        names, codes, cuts = z['record_id'].tolist(), z['code'].tolist(), z['offsets']
        assert len(names) == len(set(names)) == 150
        assert mask.shape == (116435, 3) and mask.dtype == np.bool_
        assert cuts[0] == 0 and cuts[-1] == len(mask) and len(cuts) == 151
        assert (np.diff(cuts) % 5 == 1).all()
        for i, code in enumerate(codes):
            x = mask[cuts[i]:cuts[i+1]]
            fields = [1, len(x), x.any(1).sum(), *x.sum(0)]
            counts.setdefault(code, np.zeros(6, dtype=np.int64))
            counts[code] += fields
    reports = csv_rows('by_task.csv')
    assert len(reports) == len(counts) == 15
    for row in reports:
        fields = ['clips', 'n', 'first_any', 'first_pad', 'first_finger', 'first_palm']
        assert counts[row['code']].tolist() == [int(row[field]) for field in fields]
    assert mask.any(1).sum() == 49440 and mask[:, 0].sum() == 35086
    assert counts['G2'][2:4].tolist() == [4855, 198]
    assert counts['K1'][2:4].tolist() == [1416, 10]
    print('Regions: 15 tasks, 150 demonstrations, 35,086 pad / 49,440 hand ticks')


def check_forces():
    path = DATA / 'force-audit.npz'
    result = audit(path)
    expected = json.loads((DATA / 'force-audit.json').read_text())
    for key in result:
        for subset in result[key]:
            a, b = result[key][subset], expected[key][subset]
            for k in ('latest_max_N', 'selected_max_N'):
                np.testing.assert_allclose(a.pop(k), b.pop(k), rtol=1e-12)
            assert a == b, (key, subset)
    cases = json.loads(Path(__file__).with_name('contact_cases.json').read_text())
    with np.load(path, allow_pickle=False) as z:
        ids = z['record_id'].tolist()
        assert z['offsets'][-1] == 207060
        for case in cases.values():
            i = ids.index(case['source'])
            stop = int(z['offsets'][i]) + case['end_tick'] + 1
            for key, dest in [('link_force_N', 'links_N'), ('pad_force_N', 'pads_N')]:
                a = z[key][stop-5:stop]
                np.testing.assert_array_equal(a, np.array(case[dest], '<f4'))
                # Independent evaluation of the sum of distances in each case.
                x = a.astype(np.float64)
                cost = np.array([sum(np.linalg.norm(v-w) for w in x) for v in x])
                assert cost[medoid_index(a)] == cost.min()
    print('Forces: 265 stored traces, 207,060 raw samples, 41,359 windows')


def check_views():
    meta = json.loads((DATA / 'camera.json').read_text())
    for name in ['dev', 'verification']:
        rows = csv_rows('G2_' + name + '.csv')
        assert len(rows) == meta[name]['n']
        assert sorted({int(r['demo']) for r in rows}) == meta[name]['demos']
        for view, expected in meta[name]['values'].items():
            x = np.array([int(r[view]) for r in rows])
            assert x.min() == expected['min_px']
            assert (x < 64).sum() == expected['under64']
            np.testing.assert_allclose(np.minimum(x / 64., 1.).mean(), expected['fractional'])
    assert set(meta['dev']['demos']).isdisjoint(meta['verification']['demos'])
    a = csv_rows('Heat_visibility.csv')
    assert len(a) == 235
    assert [int(a[134][k]) for k in ('A_plate','A_plate_no_arm','B_plate','B_plate_no_arm')] == [259,2147,1228,1228]
    for cam in ['A', 'B']:
        key = cam + '_plate'
        ratios = np.array([float(r[key]) / int(r[key+'_no_arm']) for r in a])
        np.testing.assert_allclose(ratios, [float(r[key+'_ratio']) for r in a])
        np.testing.assert_allclose(ratios.min(), meta['Heat_illustrative'][key]['min'])
    groups = csv_rows('Heat_initial_A_groups.csv')
    assert len(set(r['layout'] for r in groups)) == len(groups) == 50
    assert all(len(r['image_sha256']) == 64 and r['goals'].split() == ['0','1','2'] for r in groups)
    readings = csv_rows('Heat_readings.csv')
    assert len(readings) == 150
    for group in groups:
        sub = [r for r in readings if r['layout']==group['layout']]
        assert sorted(r['hot'] for r in sub) == ['0','1','2']
        # The CSV stores the initial A identifier, not three independent image hashes.
        assert all(r['rgb_sha']==group['image_sha256'] for r in sub)
        for r in sub:
            assert np.isfinite([float(r[f'median{i}_C']) for i in range(3)]).all()
    np.testing.assert_allclose([[float(r[f'median{i}_C']) for i in range(3)] for r in readings[:3]],
                               [[34.65,23.40,14.70],[14.45,34.75,23.50],[23.35,14.55,34.80]])
    pairs = json.loads((DATA / 'compiled.json').read_text())
    assert len({row[0] for row in pairs}) == len(pairs) == 130
    assert all(b-a == 4 for _,a,b,_ in pairs)
    print('Views: G2 110 + 44 samples, Heat 235 frames, 50 static groups')


def check_selection():
    plan = json.loads((ROOT / 'kit/stock_mount_plan.json').read_text())
    rig = json.loads((ROOT / 'kit/rig.json').read_text())
    centres = np.asarray([rig['sense_heat']['xyz'],rig['listen']['xyz']])
    views = json.loads((DATA/'views.json').read_text())
    assert len({r['key'] for r in views}) == len(views) == 210
    for name in ['dev','verification']:
        rows = [r for r in views if r['split'] == name]
        tasks = sorted(set(r['code'] for r in rows))
        assert len(tasks) == 15 and len(rows) == 15*len(plan[name])
        assert all(sorted(r['demo'] for r in rows if r['code']==k)==plan[name] for k in tasks)
        columns = rows[0]['columns']
        assert len(columns) == (12 if name == 'dev' else 4)
        assert all(r['columns'] == columns for r in rows)
        x = np.array([r['pixels'] for r in rows])
        assert x.shape == (len(rows),11,len(columns))
        ranking = {16:{},64:{},256:{}}
        for report in csv_rows(name + '_candidates.csv'):
            key = report['view']
            dist = min(r['clearance_m'][key] for r in rows)
            gap = np.linalg.norm(centres - plan['candidates'][key][0], axis=1).min()
            np.testing.assert_allclose([dist*1000, gap*1000],
                                       [float(report['min_arm_mm']),float(report['nearest_other_mm'])])
            allowed = dist >= .1 and gap >= .09
            assert allowed == (report['eligible']=='True')
            for cap, field in [(16,'worst16'),(64,'worst_task'),(256,'worst256')]:
                per_demo = np.minimum(x[:,:,columns.index(key)]/cap,1).mean(1)
                per_task = np.array([per_demo[[r['code']==k for r in rows]].mean() for k in tasks])
                np.testing.assert_allclose(per_task.min(),float(report[field]))
                if cap == 64:
                    np.testing.assert_allclose(per_task.mean(),float(report['mean_support']))
                if allowed:
                    ranking[cap][key] = per_task.min()
        if name == 'dev':
            assert [max(a,key=a.get) for a in ranking.values()] == ['high_left','high_left','high_right']
        else:
            assert ranking[64]['high_left'] > ranking[64]['front']
            a = np.array([r['depth'] for r in rows])
            assert ((a[:,3]>0).sum(),(a[:,4]>0).sum()) == (5,60)
    print('Camera selection: 2,310 stored poses, 10 candidates, 16/64/256 px sensitivity checked')



if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run without -O')
    check_contacts()
    check_forces()
    check_views()

    check_selection()
