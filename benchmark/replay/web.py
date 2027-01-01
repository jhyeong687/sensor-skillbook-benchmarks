"""Check the public clips against the raw 500 Hz archive without simulation."""
import argparse
import base64
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from check import BASE, K, Pads, read, window_stats


def decode(s, dtype):
    return np.frombuffer(base64.b64decode(s, validate=True), dtype=dtype)


def unpack(path, *, comparison=False):
    s = path.read_text().strip()
    assert s.startswith('window.sensorClip(') and s.endswith(');')
    name, encoded = json.loads('[' + s[len('window.sensorClip('):-2] + ']')
    data = json.loads(gzip.decompress(base64.b64decode(encoded, validate=True)))
    if comparison:
        assert name == path.stem == ('stock_' if data['geometry']=='stock' else '')+data['code']
    else:
        assert name == 'live_'+path.stem and data['code'] == path.stem
    return data


def inspect_movie(path, rec, probe):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == rec['clip_sha']
    if not probe:
        return
    response = subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(path)])
    video, audio = json.loads(response)['streams']
    assert video['codec_name'] == 'h264' and audio['codec_name'] == 'aac'
    assert int(video['nb_frames']) == rec['n']
    assert (video['width'], video['height']) == (2*rec['w'], 2*rec['h'])
    assert int(audio['sample_rate']) == 48000 and audio['channels'] == 1
    assert abs(float(Fraction(video['r_frame_rate']))*rec['dt']-1) < 1.e-10
    for stream in (video, audio):
        assert float(stream['start_time']) == 0.
        assert abs(float(stream['duration'])-rec['n']*rec['dt']) < .001


def check(root, probe):
    pads = Pads()
    path = root/'readings/replay'
    for f in ('moments.json', 'aligned.csv', 'brief.csv', 'records.csv', 'summary.json'):
        assert (BASE/f).read_bytes() == (path/f).read_bytes()
    clips = read(path/'clips.json')
    assert len(clips) == len({a['id'] for a in clips}) == len({a['code'] for a in clips}) == 27
    assert len(list((root/'data/replay').glob('*.js'))) == 27
    assert len(list((root/'media/replay').glob('*.mp4'))) == 27
    layout = np.loadtxt(K/'kit/layout.csv', delimiter=',')
    samples = frames = clicks = 0
    cases = read(BASE/'moments.json')['cases']
    windows = json.loads((root/'data/replay-windows.js').read_text().split('=', 1)[1].strip().rstrip(';'))
    assert set(windows) == set(cases)
    for item in clips:
        code, key = item['code'], item['id']
        j = pads.order[key]
        meta = pads.meta[j]
        d = unpack(root/'data/replay'/(code+'.js'))
        assert d['source'] == key and d['geometry'] == meta['profile']
        raw, status = pads.get(key)
        stride = 11 if meta['profile']=='m3l' else 25
        n = len(raw)
        assert d['n'] == item['n'] == meta['steps']+1 and 0 <= d['focus'] < d['n']
        assert d['stride'] == stride and d['dt'] == stride/500 and d['recordedHz'] == 500
        assert d['tactileHash'] == meta['tactile_sha']
        assert d['video'] == code+'.mp4'
        assert n == item['samples'] == 1+(d['n']-1)*stride
        assert (d['width'], d['height']) == (item['w'], item['h'])
        assert len(d['circles']) == len(d['depthPixels']) == d['n']
        valid = np.array(d['depthPixels'])
        assert np.min(valid)>=0 and np.max(valid)<=item['w']*item['h']
        assert np.count_nonzero(valid) == item['frames_with_depth']
        assert len(decode(d['heat'], '<i2')) == d['n']*768
        assert len(decode(d['wave'], '<i2')) == (n-1)*4
        assert np.all(np.array(d['heatTimes']) <= (np.arange(d['n'])*stride*2)[:, None])
        p = d['points']
        idx = decode(p['ids'], 'u1')
        offsets = np.asarray(p['offsets'])
        assert offsets[0] == 0 and len(offsets) == n+1 and offsets[-1] == len(idx)
        assert np.max(idx, initial=0) < 154 and np.min(np.diff(offsets)) >= 0
        np.testing.assert_array_equal(p['positions'], layout)
        row = np.repeat(np.arange(n), np.diff(offsets))
        assert np.all(np.diff(row*154+idx)>0)
        data = np.zeros((n, 154, 3), dtype='<f4')
        data[row, idx] = decode(p['xyz'], '<f4').reshape(-1, 3)
        assert data.tobytes() == raw.tobytes(), key
        x = np.linalg.norm(raw.sum(2, dtype='d'), axis=-1)
        assert d['peakTick'] == item['peak'] == int(x.max(1).argmax())
        if stride == 25:
            region = decode(d['region'], 'u1').reshape(n, 4)
            assert np.array_equal(region[:, 0], (status & 3)>0)
            assert np.all(region[(status & 12)>0, 3])
            _, isolated = window_stats(x, status)
            assert sorted(d['quiet']) == isolated.tolist()
            assert set(d['quiet']).issubset(d['pulses'])
            for t in d['pulses']:
                start = (t//25)*25
                assert t%25 != 0 and status[t]&3 and status[t]&12 == 0
                assert x[t].max()>.01 and not x[[start, start+25]].any()
            for i, markers in enumerate(d['circles']):
                for part, *xy in markers:
                    assert region[i*stride, part//2] and len(xy) == 3
                    assert all(loc is None or all(0 <= v <= 1 for v in loc) for loc in xy)
        else:
            assert d['region'] is None and not d['quiet'] and not d['pulses']
            with np.load(K/'reference/setup'/(code+'.npz')) as prior:
                force = prior['tile_force_N'].sum((2, 3), dtype='d')
                assert abs(force-raw[::11].sum(2, dtype='d')).max() < 1.e-4
        if code in cases:
            r = cases[code]
            assert {k:v for k,v in r.items() if k!='solver'} == windows[code]
            start = r['start']
            assert r['key']==key and start == (r['tick']//25)*25
            np.testing.assert_allclose(r['force_N'], x[start:start+26], rtol=1.e-12, atol=1.e-12)
            if 'solver' in r:
                changes = (np.flatnonzero((abs(np.diff(x, axis=0))>50).any(1))+1).tolist()
                assert changes == r['changes_above_50']
                for tick, record in r['solver'].items():
                    np.testing.assert_allclose(record['pad_N'], x[int(tick)], atol=1.e-9, rtol=1.e-10)
        inspect_movie(root/'media/replay'/d['video'], item, probe)
        samples += n
        frames += d['n']
        clicks += len(d['pulses'])
    assert frames == 4664 and samples == 111794
    print(len(clips), 'clips,', frames, 'frames,', samples, 'tactile samples,', clicks, 'time markers')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('docs', type=Path)
    cli.add_argument('--probe', action='store_true', help='Also inspect video and audio clocks with ffprobe')
    opts = cli.parse_args()
    if not __debug__:
        cli.error('Run without -O')
    check(opts.docs, opts.probe)
