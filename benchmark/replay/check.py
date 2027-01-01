"""Offline verification. NumPy only. This never opens a simulator or a policy."""
from pathlib import Path
from collections import defaultdict
import argparse
import csv
import hashlib
import io
import json

import numpy as np

K = Path(__file__).resolve().parents[1]
REF = K / 'reference'
BASE = REF / 'replay'
THRESHOLDS = (.01, 20, 50, 75, 100, 150, 200, 300, 500)


def read(s):
    return json.loads(s.read_text())


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def triples(a):
    return np.linalg.norm(a, axis=-1)


def field(x):
    return dict(peak_N=float(x.max()), side_ticks={str(v): int((x > v).sum()) for v in THRESHOLDS},
                samples=len(x), loaded_records=int((x > .01).any()))


class Pads:
    def __init__(self):
        with np.load(BASE/'pads.npz', allow_pickle=False) as z:
            self.ids, self.xyz, self.offset, self.status = (z[k] for k in ('index', 'xyz', 'offset', 'status'))
        self.meta = read(BASE/'manifest.json')
        keys = [v['key'] for v in self.meta]
        self.order = {k: i for i, k in enumerate(keys)}
        assert len(self.order) == len(self.meta) == len(self.offset)-1 == 270
        assert self.offset[0] == 0 and self.offset[-1] == len(self.status)
        assert np.all(self.ids[1:] > self.ids[:-1]) and self.ids[-1] < len(self.status)*154
        assert self.xyz.shape == (len(self.ids), 3) and self.xyz.dtype == np.float32
        assert np.isfinite(self.xyz).all() and (self.status < 16).all()

    def get(self, key):
        i = self.order[key]
        start, end = self.offset[i:i+2]
        a, b = np.searchsorted(self.ids, [start*154, end*154])
        z = np.zeros(((end-start)*154, 3), dtype='<f4')
        z[self.ids[a:b] - start*154] = self.xyz[a:b]
        assert sha(z) == self.meta[i]['tactile_sha']
        return z.reshape(-1, 2, 77, 3), self.status[start:end]


def window_stats(x, status, threshold=.01):
    """Both pads jointly silent. Intervals cannot cross a reset or touch the next window."""
    peak = x.max(1)
    loaded = peak > threshold
    outside = (status & 3 != 0) & (status & 12 == 0)
    above = loaded & outside
    zero = peak == 0
    solitary = above & np.r_[False, zero[:-1]] & np.r_[zero[1:], False]
    def count(mask):
        return int(np.count_nonzero(mask))
    def inside(mask):
        return mask[1:].reshape(-1, 25)[:, :-1].any(axis=1)
    five = zero[::5]
    both = zero[::25][:-1] & zero[::25][1:]
    quiet = inside(above) & both
    all_six = five[1:].reshape(-1, 5).all(axis=1) & five[::5][:-1]
    ticks = np.flatnonzero(solitary)[np.flatnonzero(solitary) % 25 != 0]
    missed = ticks[all_six[ticks//25]]
    out = dict(windows=(len(x)-1)//25, quiet_ends=count(quiet),
               quiet_10ms=count(inside(above) & all_six),
               lone_windows=count(inside(solitary) & all_six), lone_ticks=len(missed),
               any_lone=count(solitary), off_10ms=count(solitary & (np.arange(len(x)) % 5 != 0)))
    assert out['lone_windows'] <= out['quiet_10ms'] <= out['quiet_ends'] <= out['windows']
    return out, missed


def summarize(items):
    groups = {}
    for label in items[0]['curves']:
        dataset = [row['curves'][label] for row in items]
        counts = {str(v): sum(row['side_ticks'][str(v)] for row in dataset) for v in THRESHOLDS}
        peak = max(range(len(items)), key=lambda j: dataset[j]['peak_N'])
        groups[label] = dict(side_ticks=counts, peak_N=dataset[peak]['peak_N'],
                            peak_key=items[peak]['id'], samples=sum(x['samples'] for x in dataset),
                            loaded=sum(x['loaded_records'] for x in dataset))
    meta = [row['meta'] for row in items]
    ans = dict(records=len(items), actions=sum(m['steps'] for m in meta),
               projection_error_N=max(m['max_projection_error_N'] for m in meta),
               warnings=sum(m['warnings'] for m in meta), curves=groups,
               peak_jump_N=max(row['jump_N'] for row in items),
               max_taxel_N=max(row['single_N'] for row in items),
               jumps={str(v): sum(row['jumps'][v] for row in items) for v in [20, 50, 75, 100, 200]})
    if 'windows' in items[0]:
        ans.update(constraints=sum(m['constraints'] for m in meta), max_residual_N=max(m['max_normal_residual_N'] for m in meta),
                   external_records=sum(bool(r['external_ticks']) for r in items),
                   windows={str(value): {
                       k: sum(row['windows'][value][k] for row in items)
                       for k in items[0]['windows'][value]} for value in items[0]['windows']})
        for level, total in ans['windows'].items():
            for name in ['quiet_ends', 'quiet_10ms', 'lone_windows']:
                total[name+'_records'] = sum(bool(row['windows'][float(level)][name]) for row in items)
    else:
        ans.update(native_state_matches=sum(r['meta']['identical_state_count'] for r in items))
    return ans


def csvtext(rows):
    s = io.StringIO(newline='')
    writer = csv.DictWriter(s, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return s.getvalue()


def run():
    pads = Pads()
    with np.load(BASE/'supplement.npz', allow_pickle=False) as inp:
        supplement = {k: inp[k] for k in inp.files}
    earlier = {}
    for kind, prefix in [('stock', ''), ('fitted', 'fitted-')]:
        with np.load(REF/'setup'/(prefix+'pad-points.npz'), allow_pickle=False) as z:
            assert z['record_id'].tolist() == list(pads.order)[:267]
            ends = z['frame_offsets']
            earlier[kind] = dict(zip(z['record_id'], np.split(triples(z['direct_N'].astype(float)), ends[1:-1])))
    pairs = defaultdict(list)
    for event in read(BASE/'alignment.json'):
        pairs[event['key']].append(event)
    previous = {(r['profile'],r['id'],r['side'],r['tick']*5):r for r in read(REF/'setup/contact-extremes.json')}
    tab, events, matched = [], [], []
    grouped = defaultdict(list)
    for m in pads.meta:
        key = m['key']
        pin = m['profile'] == 'm3l'
        label = 'M3L' if pin else 'LIBERO' if key.startswith('task_') else m['code']
        if key in supplement:
            commands = supplement[key]
        else:
            with np.load(REF/'stock_contact/traces'/(key+'.npz'), allow_pickle=False) as z:
                commands = z['actions']
                assert sha(z['initial']) == m['initial_sha']
        assert len(commands) == m['steps'] and sha(commands) == m['action_sha']
        z, status = pads.get(key)
        assert len(z) == m['samples'] == 1+len(commands)*(11 if pin else 25)
        assert m['raw_vs_sent_exact'] and not m['warnings'] and m['max_projection_error_N'] < 1e-4
        x = triples(z.sum(2, dtype='d'))
        assert abs(x.max() - m['peak_pad_N']) < 1e-4
        t, side = map(int, np.unravel_index(x.argmax(), x.shape))
        diff = abs(np.diff(x, axis=0))
        d, k = map(int, np.unravel_index(diff.argmax(), diff.shape))
        curves = {'live_2ms': field(x)}
        row = dict(id=key, meta=m, curves=curves, jump_N=float(diff.max()),
                   jumps={v: int((diff > v).sum()) for v in [20, 50, 75, 100, 200]},
                   single_N=float(triples(z.astype(float)).max()))
        entry = dict(id=key, group=label, code=m['code'], actions=m['steps'], samples=len(z),
                     peak_N=round(x.max(), 7), peak_side=side, peak_tick=t, peak_ms=2*t,
                     max_delta_N=round(diff.max(), 7), delta_side=k, delta_tick=d+1,
                     peak_taxel_N=round(row['single_N'], 7), over_50=int((x>50).sum()),
                     over_100=int((x>100).sum()), over_200=int((x>200).sum()))
        if pin:
            assert m['identical_state_count'] == m['steps']+1 and not any(m['sources'].values())
            assert np.max(abs(m['initial_N']-x[0])) < 1.e-4
        else:
            row['external_ticks'] = int(np.count_nonzero(status & 3))
            for kind in earlier:
                prev = earlier[kind][key]
                assert x[::5].shape == prev.shape
                curves[kind+'_10ms'] = field(prev)
                entry[kind+'_10ms_peak_N'] = round(prev.max(), 7)
            curves['live_10ms'] = field(x[::5])
            row['windows'] = {}
            for value in (.01, .1, 1.):
                vals, missed = window_stats(x, status, value)
                row['windows'][value] = vals
                if value == .01:
                    for tick in missed:
                        events.append(dict(id=key, tick=tick, time_ms=tick*2, window_ms=tick//25*50,
                                           peak_N=round(x[tick].max(), 7), side=int(x[tick].argmax())))
            entry.update(live_10ms_peak_N=round(x[::5].max(), 7),
                         external_ticks=row['external_ticks'], **row['windows'][.01])
            for p in pairs[key]:
                k, i, mode = p['side'], p['tick'], p['profile']
                original = previous.pop((mode, key, k, i))
                v = earlier[mode][key][i//5, k]
                assert abs(v-p['previous_N']) < 1.e-4 and v > 200 and original['owner'] == p['body']
                ids = np.array(p['matched_ticks'], dtype=int)
                assert np.all(status[ids] & (1 << k)) and np.all(np.diff(ids)>0)
                best = int(ids[x[ids, k].argmax()]) if len(ids) else None
                assert best == p['strongest_tick']
                matched.append(dict(profile=mode, id=key, side=k, owner=p['body'],
                                    prior_ms=i*2, prior_N=round(v, 7), ticks_with_body=len(ids),
                                    nearest_ms=int(abs(ids-i).min()*2) if len(ids) else '',
                                    same_tick=int(i in ids), new_at_prior_ms_N=round(x[i,k], 7),
                                    new_with_body_peak_N='' if best is None else round(x[best,k], 7),
                                    new_with_body_peak_ms='' if best is None else best*2))
        tab.append(entry)
        grouped[label].append(row)
    assert not previous and len(matched) == 98
    summary = {k: summarize(rows) for k, rows in grouped.items()}
    for mode in ('stock', 'fitted'):
        pts = [r for r in matched if r['profile'] == mode]
        valid = [r for r in pts if r['ticks_with_body']]
        summary['LIBERO']['curves'][mode+'_10ms'].update(old_above_200=len(pts), same_body=len(valid),
             same_tick=sum(r['same_tick'] for r in valid),
             within_50ms=sum(r['nearest_ms'] <= 50 for r in valid), matched_peak_N=max(r['new_with_body_peak_N'] for r in valid))
    return {'summary.json': json.dumps(summary, indent=2, allow_nan=False)+'\n',
            'records.csv': csvtext(tab), 'aligned.csv': csvtext(matched), 'brief.csv': csvtext(events)}


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    if not __debug__:
        cli.error('Run without -O')
    cli.add_argument('--write', action='store_true', help='Rebuild derived files, without opening any simulator')
    options = cli.parse_args()
    output = run()
    for name, content in output.items():
        if options.write:
            (BASE / name).write_text(content)
        else:
            assert (BASE / name).read_text() == content, name
    print('Verified raw tactile records for 270 archived inputs and recomputed four result files.')
