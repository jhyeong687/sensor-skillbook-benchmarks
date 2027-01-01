"""Pack recorded 500 Hz arrays. Reads files only. See REPLAY.ko.md."""
from pathlib import Path
from collections import defaultdict
import argparse
import hashlib
import json

import numpy as np

K = Path(__file__).resolve().parents[1]
SETUP = K / 'reference/setup'


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def panda(path, raw, previous):
    """Identify the partner from engine indices, independently of the projected force."""
    with np.load(path / 'contact-solver.npz', allow_pickle=False) as z:
        r, g, bodies = z['rows'], list(z['geom']), z['body']
        ii = [g.index(f'gripper0_finger{i}_pad_collision') for i in (1, 2)]
        names = list(z['columns'])
    assert names[:7] == ['tick', 'geom1', 'geom2', 'dim', 'state', 'dist_m', 'margin_m']
    assert names[13:16] == ['normal_N', 'shear1_N', 'shear2_N']
    assert np.all(r[:, 5] < 0) and np.all(r[:, 6] == 0)
    active = r[:, 13:16].any(axis=1)
    tick = r[:, 0].astype(int)
    internal = np.char.startswith(bodies, 'gripper') | np.char.startswith(bodies, 'robot')
    partners = defaultdict(list)
    # Bits 0,1 external load by side, bits 2,3 self-load by side.
    status = np.zeros(len(raw), dtype='u1')
    for side, pad in enumerate(ii):
        for a, b in ((1, 2), (2, 1)):
            which = (r[:, a] == pad) & active
            t, other = tick[which], r[which, b].astype(int)
            self_hit = internal[other]
            status[t[~self_hit]] |= 1 << side
            status[t[self_hit]] |= 4 << side
            if previous:
                for name in set(s['owner'] for s in previous):
                    partners[side, name].append(t[bodies[other] == name])
    for side in range(2):
        assert np.all((status[raw[:, side].any(axis=(1, 2))] & (5 << side)) != 0)
    aligned = []
    for item in previous:
        target, side, start = item['owner'], item['side'], item['tick']*5
        times = np.unique(np.concatenate(partners[side, target]))
        assert start < len(raw)
        vec = raw[:, side].sum(1, dtype=float)
        mag = np.linalg.norm(vec, axis=1)
        best = int(times[mag[times].argmax()]) if len(times) else None
        aligned.append(dict(profile=item['profile'], key=path.name, side=side, body=target,
                            tick=start, previous_N=float(np.linalg.norm(item['pad_N'])),
                            matched_ticks=times.tolist(), strongest_tick=best))
    return status, aligned


def pack(src, dest):
    dest.mkdir(exist_ok=True, parents=True)
    past = {}
    for r in json.loads((SETUP/'contact-extremes.json').read_text()):
        k = (r['profile'], r['id'], r['side'], r['tick'])
        if k in past:
            assert past[k]['owner'] == r['owner'] and past[k]['pad_N'] == r['pad_N']
        past[k] = r
    old = defaultdict(list)
    for row in past.values():
        old[row['id']].append(row)
    with np.load(SETUP / 'pad-points.npz') as z:
        inputs = [src/'panda'/key for key in z['record_id']]
    inputs.extend(src/'m3l'/str(i) for i in range(20100, 20103))
    rows, matches, indices, vectors, flags = [], [], [], [], []
    offsets = [0]
    for path in inputs:
        meta = json.loads((path / 'audit.json').read_text())
        pin = meta['profile'] == 'm3l'
        key = meta['key']
        assert key == ('m3l_' if pin else '') + path.name
        with np.load(path/'contact-raw.npz') as z:
            raw = z['force_N']
            assert raw.dtype == np.float32 and np.isfinite(raw).all()
            assert raw.shape == (meta['samples'], 2, 77, 3)
            assert np.array_equal(z['tick'], np.arange(len(raw)))
            assert np.max(abs(z['time_s'] - np.arange(len(raw))/500)) < 1e-9
        assert sha(raw) == meta['tactile_sha'] and meta['raw_vs_sent_exact']
        assert meta['warnings'] == 0 and meta['samples'] == 1+meta['steps']*(11 if pin else 25)
        if pin:
            status = np.zeros(len(raw), dtype='u1')  # no Panda classification on M3L
        else:
            status, aligned = panda(path, raw, old[key])
            matches.extend(aligned)
        nodes = raw.reshape(-1, 3)
        ids = np.flatnonzero(nodes.view('<u4').any(1))
        indices.append((ids + offsets[-1]*154).astype('<u4'))
        vectors.append(nodes[ids])
        flags.append(status)
        offsets.append(offsets[-1]+len(raw))
        rows.append(meta)
    assert len(rows) == 270 and len(matches) == len(past) == 98
    np.savez_compressed(dest/'pads.npz', index=np.concatenate(indices), xyz=np.concatenate(vectors),
                        offset=np.array(offsets), status=np.concatenate(flags))
    (dest/'manifest.json').write_text(json.dumps(rows, indent=1, allow_nan=False)+'\n')
    (dest/'alignment.json').write_text(json.dumps(matches, separators=(',', ':'), allow_nan=False)+'\n')
    print(len(rows), 'records;', offsets[-1], 'ticks;', sum(map(len, indices)), 'stored vectors')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    if not __debug__:
        cli.error('Run without -O')
    cli.add_argument('source', type=Path)
    cli.add_argument('output', type=Path)
    options = cli.parse_args()
    pack(options.source, options.output)
