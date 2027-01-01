"""Compare every v4 tactile sample with saved contacts. No episode or policy.

Usage: python tests/check_readouts.py ../docs (or the extracted Project-Page)
"""
import base64
import gzip
import json
from pathlib import Path
import sys
import numpy as np
from verify_gallery import ROOT,grid,read,array
from kit.skillbook_touch import LAYOUT
from kit.recorded_pads import Archive


def unpack(path):
    s=path.read_text(encoding='utf8').strip()
    head='window.sensorClip('
    assert s.startswith(head) and s.endswith(');')
    ident,payload=json.loads('['+s[len(head):-2]+']')
    obj=json.loads(gzip.decompress(base64.b64decode(payload,validate=True)))
    assert path.stem==ident==('stock_' if obj['geometry']=='stock' else '')+obj['code']
    return obj


def decode(data):
    n=(data['n']-1)*data['stride']+1
    packed=data['points']
    assert np.array_equal(LAYOUT,np.asarray(packed['positions']))
    idx=array(packed['ids'],(-1,),'u1')
    of=np.asarray(packed['offsets'])
    assert len(of)==n+1 and of[0]==0 and of[-1]==len(idx) and np.all(np.diff(of)>=0)
    t=np.repeat(np.arange(n),np.diff(of))
    assert (idx<154).all() and np.all(np.diff(t*154+idx)>0)
    v=np.zeros((n,154,3),dtype='<f4')
    v[t,idx]=array(packed['xyz'],(len(idx),3))
    return v.reshape(n,2,77,3)


def check(pages):
    files=sorted((pages/'data/readouts').glob('*.js'))
    assert len(files)==37
    observed=set()
    total=video=short=0
    for profile in ('stock','fitted','m3l'):
        arc=Archive(profile)
        stride=1 if profile=='m3l' else 5
        for f in sorted((pages/'data/sync').glob(profile+'_*.js')):
            clip=read(f)
            code=clip['code']
            filename=('stock_' if profile=='stock' else '')+code+'.js'
            data=unpack(pages/'data/readouts'/filename)
            assert data['geometry']==profile and data['video']==f.stem+'.mp4'
            assert (pages/'media/sync'/data['video']).is_file()
            if profile!='m3l':
                expected_view,near={'lab':('right',40),'Heat':('front',40)}.get(code,('high_left',70))
                if code in ('Heat','lab'):
                    assert clip['depthRangeMM']==data['depthRangeMM']==[near,2000]
                    assert data['depthPixels']==clip['goodD'] and len(clip['goodD'])==data['n']
                    assert 0<min(clip['goodD'])<=max(clip['goodD'])<=data['width']*data['height']
                assert clip['near']==near and clip['notes']==expected_view
            assert data['stride']==stride and data['dt']==clip['dt'] and data['n']==clip['n']
            assert len(data['circles'])==clip['n']
            assert data['circles']==[[[int(h[0]),*h[2:5]] for h in e[5]] for e in clip['events']]
            expected,q=arc.project(clip['key'])
            v=decode(data)
            np.testing.assert_allclose(v,expected,rtol=1e-6,atol=1.e-7)
            totals=v.sum(2,dtype=float)
            assert np.max(abs(totals-q['direct']))<1e-4
            assert np.max(abs(totals[::stride]-grid(clip).sum(2,dtype=float)))<1e-4
            ref=np.linalg.norm(q['direct'],axis=-1).max(-1)
            if stride==5:
                np.testing.assert_array_equal(array(data['region'],(len(v),4),'u1'),q['region'])
                start=np.flatnonzero((ref[:-1:5]<=.01)&(ref[5::5]<=.01)&(ref[1:].reshape(-1,5).max(1)>.01))*5
                pulses=[i+1+int(np.argmax(ref[i+1:i+5])) for i in start]
                assert sorted(data['pulses'])==[i for i in pulses if q['region'][i,0]]
                if profile=='fitted' and code=='Heat':
                    assert data['pulses']==[421]
                    np.testing.assert_allclose(ref[420:426],[0.,7.892639,.007658,0,0,0],atol=1.e-6)
            else:
                assert data['pulses']==[] and data['region'] is None
            assert data['peakTick']==np.linalg.norm(totals,axis=-1).max(-1).argmax()
            assert 0<=data['focus']<data['n']
            assert array(data['heat'],(-1,),'<i2').size==768*data['n']
            assert array(data['wave'],(-1,),'<i2').size==2*round((data['n']-1)*data['dt']*1000)
            assert np.all(np.array(data['heatTimes'])<=np.arange(data['n'])[:,None]*1000*data['dt']+.001)
            observed.add(filename)
            total+=len(v);video+=data['n'];short+=len(data['pulses'])
    assert observed=={p.name for p in files}
    print(f'{len(files)} clips, {video} encoded frame records, {total} archived tactile frames, {short} in-between markers. OK')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Checks require assertions')
    check(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'docs')
