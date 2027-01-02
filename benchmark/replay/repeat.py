"""Reproduce one archived command sequence, without a policy or score request.

Use the Panda or M3L interpreter as described in REPLAY.ko.md. The input is a
key in the signed-force archive. No generated actions or arbitrary trajectories.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

from check import BASE, K, Pads, sha

sys.path[:0] = [str(K), str(K/'extras')]


def inputs(meta):
    name = meta['key']
    if name.startswith('task_'):
        from kit.stock_panel import lookup, check, entry, series
        _, number, _, episode = name.split('_')
        row, demo = lookup(int(number)), int(episode)
        assert demo in series(row) and entry(row, demo) == name
        path = K/'reference/stock_contact/traces'/(name+'.npz')
        checked = check(path, row, demo)
        assert checked['source_action_sha'] == meta['action_sha']
        with np.load(path, allow_pickle=False) as z:
            actions = z['actions']
    else:
        with np.load(BASE/'supplement.npz', allow_pickle=False) as z:
            actions = z[name]
    assert sha(actions) == meta['action_sha'] and len(actions) == meta['steps']
    assert np.isfinite(actions).all()
    actions.setflags(write=False)
    return actions


def session(meta, dest, seven):
    if meta['profile'] == 'm3l':
        from m3l_interface import Session
        return Session(mode='A', seed=int(meta['code']), out=dest, fmt='skillbook77', contract=True)
    from kit.bench import init
    from kit.bridge import Episode
    init()
    key = meta['key']
    if key.startswith('task_'):
        _, number, _, episode = key.split('_')
        # Reproduce the historical packet hashes at their original size.
        # New benchmark sessions, including --demo starts, default to 256.
        config = dict(domain='stock', code=str(int(number)), demo=int(episode),
                      view_b='high_left', resolution=128)
    else:
        assert key in ('heat_0_00', 'lab_321_0')
        config = dict(domain='lab' if key=='lab_321_0' else 'bowls',
                      seed=321, goal=0, endpoint=4, layout=0)
    return Episode(**config, geometry='compliant', contract=True, touch_format='skillbook77',
                   protocol='A' if seven else 'B', fixed=None if seven else ['feel_contact'],
                   directory=dest)


def replay(bank, key, dest, seven):
    import mujoco as mj
    meta = bank.meta[bank.order[key]]
    is_pin = meta['profile'] == 'm3l'
    if mj.__version__ != meta['mujoco']:
        raise ValueError('Use MuJoCo '+meta['mujoco']+' for this recording')
    actions = inputs(meta)
    seven = bool(seven or is_pin)
    packet = 11 if is_pin else 25
    digest, sent = hashlib.sha256(), hashlib.sha256()
    ids = []
    signals = {}
    with session(meta, dest, seven) as e:
        if is_pin:
            from m3l_sensors import state
            model, data = e.b.sim, e.b.mj_data
            start = sha(state(model, data))
        else:
            from kit.stock_contact import state
            model, data = e.e.sim.model._model, e.e.sim.data._data
            start = sha(e.e.get_sim_state())
            assert e.geometry == 'compliant'
        if start != meta['initial_sha']:
            raise ValueError('Initial state differs from the archived state')
        # The two raw host recorders were enabled on construction. Avoid writing
        # a separate, duplicate packet file at each boundary.
        e.directory = None
        for j in range(len(actions)+1):
            cmd = {'op':'move', 'actions':[actions[j-1].tolist()]} if j else {'op':'begin'}
            hdr, buf = e.handle(cmd)
            assert len(buf) == (7 if seven else 1) and not data.warning.number.any()
            if j == 0 and not is_pin:
                from kit.contracts import spec
                group = meta['code'] if meta['code'] in ('Heat', 'lab') else 'LIBERO'
                depth_range = spec()['profiles'][group]['depth_mm']
                assert hdr['depth_range_mm'] == depth_range
            batch = buf['feel_contact']
            t = np.arange((j-1)*packet+1 if j else 0, j*packet+1)/500.
            assert np.array_equal(hdr['sensors']['feel_contact']['sample_times_s'], t)
            assert abs(hdr['simulation_s'] - j*packet/500) < 1e-8
            assert batch.shape == (len(t), 2, 77, 3)
            sent.update(batch.tobytes())
            if seven:
                for label, samples in buf.items():
                    if label != 'feel_contact':
                        signals.setdefault(label, []).append(np.asarray(samples).copy())
            now = state(model, data)
            if is_pin:
                ids.append(sha(now))
            else:
                digest.update(now.tobytes())
        if not is_pin:
            assert sha(np.stack(e.actions)) == meta['action_sha']
        e.directory = dest
    if seven:
        np.savez_compressed(dest/'boundaries.npz', **{k: np.stack(v) for k, v in signals.items()})
    with np.load(dest/'contact-raw.npz', allow_pickle=False) as z:
        measured = z['force_N']
        assert sha(measured) == sent.hexdigest()
    reference, _ = bank.get(key)
    assert measured.shape == reference.shape
    if is_pin:
        proof = {}
        state_sha = sha(np.asarray(ids))
    else:
        from kit.contact_report import report
        proof = report(dest)
        state_sha = digest.hexdigest()
    proof.update(key=key, code=meta['code'], profile=meta['profile'], steps=len(actions),
                 inputs=7 if seven else 1, samples=len(measured), mujoco=mj.__version__,
                 warnings=0, initial_sha=start, action_sha=sha(actions), state_sha=state_sha,
                 tactile_sha=sent.hexdigest(), raw_vs_sent_exact=True,
                 same_states=state_sha == meta['state_sha'],
                 same_tactile=sent.hexdigest() == meta['tactile_sha'],
                 max_axis_difference_N=float(abs(measured-reference).max()))
    if seven and not is_pin:
        depth = np.stack(signals['measure_depth'])
        lo, hi = depth_range
        assert depth.dtype == np.dtype('<u2') and np.all((depth == 0) | ((depth >= lo) & (depth <= hi)))
        proof.update(depth_range_mm=depth_range, depth_sha=sha(depth),
                     no_depth_frames=int((~depth.any(axis=(1,2))).sum()))
        if group in ('Heat', 'lab'):
            with np.load(K/'reference/depth'/('compliant_'+group+'.npz'), allow_pickle=False) as ref:
                old = ref['depth_mm']
            assert old.shape == depth.shape
            proof['different_depth_pixels'] = int(np.count_nonzero(depth != old))
    (dest/'audit.json').write_text(json.dumps(proof, indent=2, allow_nan=False)+'\n')
    return proof


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('key', help='An existing id in reference/replay/records.csv')
    cli.add_argument('--out', type=Path, required=True, help='A new folder for this recording')
    cli.add_argument('--seven', action='store_true', help='Record the six other channels at action boundaries')
    args = cli.parse_args()
    if not __debug__:
        cli.error('Run with assertions enabled')
    bank = Pads()
    if args.key not in bank.order:
        cli.error('Expected an existing demonstration id')
    if args.out.exists():
        cli.error('Choose an unused folder')
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        result = replay(bank, args.key, Path(tmp), args.seven)
        Path(tmp).rename(args.out)
    print(json.dumps(result, indent=2))
    if not (result['same_states'] and result['same_tactile']):
        sys.exit('The local replay differs. See audit.json before drawing comparisons.')
