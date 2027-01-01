"""Match all published v3 tactile frames against archived data, without a simulator.

Usage: python tests/check_readouts.py ../docs (or the extracted Project-Page folder)
"""
import base64
import gzip
import json
from pathlib import Path
import sys
import numpy as np
from verify_gallery import ROOT, grid, read, array, delta
from kit.contact_readout import medoid_index

DATA = ROOT / 'reference/setup'


def unpack(path):
    s = path.read_text(encoding='utf8').strip()
    head = 'window.sensorClip('
    assert s.startswith(head) and s.endswith(');')
    ident, payload = json.loads('['+s[len(head):-2]+']')
    obj = json.loads(gzip.decompress(base64.b64decode(payload, validate=True)))
    assert path.stem == ident == obj['code']
    return obj


def verify_channel(data, label, raw):
    samples, count, dims = raw.shape
    assert dims == 3 and samples == 5*(data['n']-1)+1
    c = data[label]
    assert c['rowCount'] == count
    blocks = raw[1:].reshape(-1,5,count,3)
    selected = medoid_index(blocks)
    times = np.r_[0, np.arange(len(selected))*5+1+selected]
    np.testing.assert_array_equal(c['delay'], np.arange(data['n'])*50 - times*10)
    np.testing.assert_array_equal(array(c['values'], (data['n'], count, 3)), raw[times])


def check(pages):
    with np.load(DATA/'force-audit.npz', allow_pickle=False) as z:
        ids, offsets = z['record_id'].tolist(), z['offsets']
        stored = {n:z[n] for n in ['link_force_N', 'pad_force_N']}
    catalog = json.loads((ROOT/'catalog.json').read_text())
    index = {r['code']: r['id'] for r in catalog if r['code']}
    pins = {'20100','20101','20102'}
    group = set(index) | pins | {'lab','Heat'}
    scenes = sorted((pages/'data/readouts').glob('*.js'))
    assert {p.stem for p in scenes} == group and len(group) == 20
    frames = displayed = 0
    worst = 0.
    for path in scenes:
        name = path.stem
        d = unpack(path)
        n = d['n']
        assert d['dt'] == (.022 if name in pins else .05)
        assert d['video'] == ('m3l_' if name in pins else 'stock_')+name+'.mp4'
        assert (pages/'media/sync'/d['video']).stat().st_size > 0
        archived = read(pages/'data/sync'/(Path(d['video']).stem+'.js'))
        assert archived['n'] == n and archived['dt'] == d['dt']
        assert d['cells'] == archived['cells']
        assert d['circles'] == [[[int(h[0]),*h[2:5]] for h in row[5]] for row in archived['events']]
        assert 0 <= d['focus'] < n
        g = grid(d)
        array(d['heat'], (n,24,32), '<i2')
        array(d['wave'], (round((n-1)*d['dt']*1000),2), '<i2')
        pages_ms = np.array(d['heatTimes'])
        assert pages_ms.shape == (n,2) and np.all(pages_ms >= 0)
        assert np.all(pages_ms <= np.rint(np.arange(n)*1000*d['dt'])[:,None])
        if name in index:
            key = f"task_{index[name]:03d}_demo_00"
            assert key == archived['key']
            pos = ids.index(key)
            raw = {k:a[offsets[pos]:offsets[pos+1]] for k,a in stored.items()}
        else:
            with np.load(DATA/(name+'.npz'), allow_pickle=False) as z:
                raw = {k:z[k] for k in z.files}
        if name in pins:
            assert 'pad' not in d and 'link' not in d
            worst = max(worst,delta(g,raw['tile_force_N'].reshape(g.shape),name))
            delta(array(d['gridForce'],(n,2,3)),g.sum(2,dtype=float),name)
        else:
            verify_channel(d,'pad',raw['pad_force_N'])
            if 'link_force_N' in raw:
                verify_channel(d,'link',raw['link_force_N'])
            else:
                assert 'link' not in d and name == 'lab'
            worst = max(worst,delta(g.sum(2,dtype=float),raw['pad_force_N'][::5],name))
        if 'optical' in d:
            assert len(d['optical']) == n
            for pair in d['optical']:
                assert len(pair) == 2
                for value in pair:
                    if isinstance(value,str):
                        array(value,(32,32,3),'u1')
                    elif value is not None:
                        assert type(value) is int and 0 < value <= 255
        else:
            assert name in pins or name == 'Heat'
        frames += n
        displayed += n*int('link' in d)
    return dict(scenes=len(scenes), frames=frames, link_frames=displayed,
                max_abs_component_error_N=worst)


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run without -O')
    path = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'docs'
    print(json.dumps(check(path),indent=2))
