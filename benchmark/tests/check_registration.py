"""Check all saved pad contacts, spatial registration and short pulses. No dynamics."""
from pathlib import Path
import csv,hashlib,json,sys
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kit.recorded_pads import Archive,FOLDER
from kit.skillbook_touch import distribute,positions,weights,SPAN_M


def summarize(x):
    x=np.asarray(x)
    return dict(rows=len(x),median_mm=float(np.median(x)),p95_mm=float(np.quantile(x,.95)),
                max_mm=float(x.max()),over_2_mm=int((x>2).sum()),over_5_mm=int((x>5).sum()))


def windows(direct):
    # Analysis threshold only. No threshold on the sensor channel.
    v=np.linalg.norm(direct,axis=-1).max(-1)
    start=v[:-1:5]
    sample=v[1:].reshape(-1,5)
    end=sample[:,-1]
    return np.column_stack([start,sample.max(1),end])


def check(profile):
    src=Archive(profile)
    pin=profile=='m3l'
    kind='insertion' if pin else 'panda'
    gaps=[]; shifts=[]; count=0; worst=0.; excess=0.; total=0; blind=0; event=0
    box=[]; panels=[]; by_record=[]; peak=0.; max_tile=0.
    pulses=[]
    for i,key in enumerate(src.ids):
        y,q=src.project(key)
        ref=q['direct']
        assert y.shape==(len(ref),2,77,3) and np.isfinite(y).all()
        err=float(np.max(np.abs(y.sum(2,dtype=np.float64)-ref)))
        assert err<1e-4,(key,err)
        worst=max(worst,err)
        peak=max(peak,float(np.linalg.norm(ref,axis=-1).max()))
        t=q['tick'];s=q['side'];xy=q['uvn'][:,:2]
        active=np.zeros((len(y),2),bool)
        active[t,s]=True
        assert not y[~active].any(),key
        if len(t):
            # Compare batched representation with the exact streaming function.
            for j in np.unique(t[[0,len(t)//2,-1]]):
                a=t==j
                assert np.array_equal(y[j],distribute(s[a],xy[a],q['force'][a],kind))
            near,w=weights(xy,kind)
            assert np.max(abs(w.sum(1)-1))<1.e-14
            uv=(positions(kind)[near]*w[...,None]).sum(1)
            shifts.append(np.linalg.norm(uv-xy,axis=1)*1e3)
            excess=max(excess,1e3*float(np.max(np.abs(xy)-np.asarray(SPAN_M[kind])/2)))
        this=q['gap'][q['gap']>=0]
        total+=len(ref);count+=len(t)
        if pin or i<265:gaps.append(this)
        if not pin and i<265:
            reg=q['region']
            event+=int(reg[:,:3].any(1).sum())
            blind+=int((reg[:,1:3].any(1)&~reg[:,0]).sum())
            intervals=windows(ref)
            box.append(intervals)
            # Keep the audit separate from policy observations. Never infer a target.
            mask=(intervals[:,0]<=.01)&(intervals[:,1]>.01)&(intervals[:,2]<=.01)
            per_pad=np.linalg.norm(ref,axis=-1)
            for j in np.flatnonzero(mask):
                first=5*int(j)
                peak_tick=1+first+int(np.argmax(per_pad[first+1:first+5].max(1)))
                assert intervals[j,1]==per_pad[peak_tick].max()
                pulses.append([profile,key,str(src.a['code'][i]),first,peak_tick,first+5,
                               *[round(float(x),8) for x in intervals[j]],int(reg[peak_tick,0]),int(reg[peak_tick,3])])
            if src.a['code'][i]:
                panels.append(intervals)
            by_record.append([key,str(src.a['code'][i]),len(ref),len(t),len(this),
                              float(np.median(this)) if len(this) else None,
                              float(np.quantile(this,.95)) if len(this) else None,
                              float(this.max()) if len(this) else None,int(reg[:,0].sum()),
                              int((reg[:,1:3].any(1)&~reg[:,0]).sum())])
        if pin:
            with np.load(FOLDER/(key[4:]+'.npz'),allow_pickle=False) as z:
                tile=(np.column_stack((z['col']+.5,31.5-z['row']))/32-.5)*[.022,.0375]
                edge=np.max(abs(xy-tile)-np.asarray(SPAN_M[kind])/64,axis=1)
                depth=q['uvn'][:,2]
                outside=np.maximum.reduce((np.zeros(len(edge)),edge,-depth,depth-.008))
                np.testing.assert_allclose(outside,z['cell_excess_m'],atol=1e-10,rtol=0)
                max_tile=max(max_tile,1.e3*float(outside.max()))
        else:
            # Reproduce a separate legacy physical 0.5 mm binning from the side point.
            uv=np.clip(np.floor((xy*1000+8)*2).astype(int),0,31)
            old=src.a['cell'][slice(*src.a['offsets'][i:i+2])]
            assert np.array_equal(uv[:,1]*32+uv[:,0],old)
    result=dict(archives=len(src.ids),pad_rows=count,samples=total,
                max_force_error_N=worst,peak_pad_N=peak,excess_mm=excess,centroid_shift=summarize(np.concatenate(shifts)),
                visible_gap=summarize(np.concatenate(gaps)))
    if pin:result.update(max_tile_excess_mm=max_tile)
    if not pin:
        result.update(external_hand_ticks=event,external_shell_only_ticks=blind)
        for name,blocks in [('libero',box),('selected',panels)]:
            x=np.vstack(blocks)
            metrics={}
            for cutoff in [0.0001,0.01,0.1,1.0]:
                prior,any_hit,last=(x>cutoff).T
                metrics[str(cutoff)]=dict(intervals=len(x),active=int(any_hit.sum()),
                    quiet_end=int((any_hit&~last).sum()),both_ends_quiet=int((any_hit&~prior&~last).sum()))
            result[name]=metrics
        result['short_interval_peaks']=dict(records=len({p[1] for p in pulses}),
            endpoints_below_or_equal_N=.01,intervals=len(pulses),external_at_peak=sum(p[-2] for p in pulses),
            self_at_peak=sum(p[-1] for p in pulses))
        assert len(pulses)==result['libero']['0.01']['both_ends_quiet']
    return result,by_record,pulses


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Checks require assertions')
    rows=[];report={}
    events=[['geometry','record','code','start_10ms','peak_10ms','end_10ms',
             'start_N','peak_N','end_N','external_pad_at_peak','self_at_peak']]
    for label in ('stock','fitted','m3l'):
        stats,details,signals=check(label)
        events.extend(signals)
        report[label]=stats
        rows.extend([[label,*r] for r in details])
        print(label,stats['visible_gap'],stats.get('libero',{}).get('0.01'),stats['max_force_error_N'],flush=True)
    # Same commands, separate solved contacts. Never call paired distances a result.
    cases=list(csv.DictReader((FOLDER/'geometry-pairs.csv').open()))
    assert len(cases)==265 and [c['key'] for c in cases]==[r[1] for r in rows[:265]]==[r[1] for r in rows[265:]]
    for item,a,b in zip(cases,rows[:265],rows[265:]):
        assert item['code']==a[2]==b[2]
        assert {item['stock_terminal'],item['fitted_terminal']} <= {'0','1'}
        trace=ROOT/'reference/stock_contact/traces'/(item['key']+'.npz')
        with np.load(trace,allow_pickle=False) as z:
            assert hashlib.sha256(z['actions'].tobytes()).hexdigest()==item['action_sha'],trace
    report['changed_terminal']=sum(c['stock_terminal']!=c['fitted_terminal'] for c in cases)
    report['scope']='Panda pad_rows, samples and centroid include two extensions. Visible gaps and time windows are LIBERO only. M3L is archived at control boundaries.'
    report['threshold']='max over sides of the norm of net local pad force in N. For saved Panda samples only. Both endpoints at or below threshold, at least one of four interior ticks above it.'
    report['metric']='Shortest distance in mm from the object-side contact point to a visible surface of that body, excluding hand self contacts. Samples are not independent.'
    rows=[['geometry','key','code','ticks','pad_rows','external_rows','median_mm','p95_mm','max_mm','external_pad_ticks','external_without_pad_ticks']]+rows
    dest=FOLDER/'registration.json'
    if sys.argv[1:]==['--write']:
        dest.write_text(json.dumps(report,indent=2)+'\n')
        with (FOLDER/'short-events.csv').open('w') as f:csv.writer(f,lineterminator='\n').writerows(events)
        with (FOLDER/'registration.csv').open('w') as f:csv.writer(f,lineterminator='\n').writerows(rows)
    else:
        saved=json.loads(dest.read_text())
        def match(a,b):
            if isinstance(a,dict):
                assert a.keys()==b.keys()
                for k in a:match(a[k],b[k])
            elif isinstance(a,float):np.testing.assert_allclose(a,b,rtol=1e-6,atol=1.e-9)
            else:assert a==b,(a,b)
        match(report,saved)
        with (FOLDER/'registration.csv').open() as table:
            csv_rows=list(csv.reader(table))
        assert len(csv_rows)==len(rows)==531
        for archived,calculated in zip(csv_rows,rows):
            assert len(archived)==len(calculated)
            for actual,expected in zip(archived,calculated):
                if isinstance(expected,float):match(expected,float(actual))
                else:assert actual==('' if expected is None else str(expected)),(actual,expected)
        with (FOLDER/'short-events.csv').open() as table:
            previous=list(csv.reader(table))
        assert len(previous)==len(events)
        for expected,seen in zip(events,previous):
            assert len(expected)==len(seen)
            for x,y in zip(expected,seen):
                if isinstance(x,float):np.testing.assert_allclose(x,float(y),atol=1.e-7,rtol=1.e-7)
                else:assert str(x)==y
        print('Recorded contact checks passed')
