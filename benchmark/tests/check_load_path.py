"""Read archived contact rows at the exact side and tick. Never simulate.

Compile the archived XML to recover MuJoCo's inverse reference weights.
The only new quantities are algebraic coefficients and archive summaries.
No qpos, contact creation, mjData, time integration or predicted trajectory.
"""
import csv
import json
import sys
from collections import Counter,defaultdict
from pathlib import Path

import mujoco as mj
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'reference/setup'
sys.path.insert(0,str(ROOT))
from kit.alignment import local_model
from kit.contact_mount import prepare_mounted


def archive(tag, rows):
    groups=defaultdict(list)
    for c in rows:
        if c['profile']==tag:
            groups[c['id'],c['tick'],c['side']].append(c)
    p=E/(('' if tag=='stock' else 'fitted-')+'pad-points.npz')
    with np.load(p,allow_pickle=False) as z:
        log={k:z[k] for k in z.files if k in ('record_id','frame_offsets','offsets','tick','side',
                                              'force_N','direct_N','pad_face_uvn_m','region','other_hashes','other_index')}
    with np.load(E/(tag+'-separation.npz'), allow_pickle=False) as sep:
        distance=sep['dist_m']
    assert len(distance)==len(log['force_N']) and np.isfinite(distance).all()
    body=json.loads((ROOT/'kit/registration.json').read_text())['bodies']
    n=log['offsets'][265]
    positive=np.flatnonzero(distance[:n]>0)
    owners=log['other_index'][positive]
    assert (owners>=0).all()
    names=log['other_hashes'][owners]
    expected={body['microwave_1_microdoorroot']}
    if tag=='fitted':expected.add(body['microwave_1_main'])
    assert set(names.tolist())==expected
    assert not (distance[n:]>0).any()
    assert len(positive)==(60 if tag=='stock' else 109)
    assert np.max(distance)<.001
    observed = np.searchsorted(log['offsets'],positive,side='right')-1
    targets = {body[key]:key for key in ('microwave_1_main','microwave_1_microdoorroot')}
    # Establish the inherited threshold for every observed owner, not just
    # the example with the largest load. No assumption about a specific convex piece.
    for j in np.unique(observed):
        record = str(log['record_id'][j])
        with np.load(ROOT/'reference/stock_contact/traces'/(record+'.npz'),allow_pickle=False) as z:
            xml,_ = prepare_mounted(local_model(str(z['xml'])),tag)
        model = mj.MjModel.from_xml_string(xml)
        assert model.npair==0 and not model.opt.enableflags & int(mj.mjtEnableBit.mjENBL_OVERRIDE)
        for h in set(names[observed==j].tolist()):
            owner = model.body(targets[h]).id
            for side in (1,2):
                pad = model.geom('gripper0_finger%d_pad_collision'%side)
                pieces = (model.geom_bodyid==owner) & (
                    ((model.geom_contype & pad.conaffinity[0]) | (model.geom_conaffinity & pad.contype[0]))!=0)
                assert pieces.any() and pad.margin[0]==pad.gap[0]==0.
                assert (model.geom_margin[pieces]==.001).all() and (model.geom_gap[pieces]==0).all()
        del model
    loads=np.linalg.norm(log['force_N'][positive].astype(float),axis=-1)
    top=positive[loads.argmax()]
    trace=np.searchsorted(log['offsets'],top,side='right')-1
    gap_info=dict(positive_contacts=len(positive),rows=int(n),largest_N=round(float(loads.max()),5),
                  largest_dist_mm=round(float(distance[top])*1000,6),
                  record=str(log['record_id'][trace]),tick=int(log['tick'][top]))
    found=set()
    counts=Counter()
    for j,rec in enumerate(log['record_id'][:265]):
        i,k=log['frame_offsets'][j:j+2]
        mag=np.linalg.norm(log['direct_N'][i:k],axis=-1)
        a,b=log['offsets'][j:j+2]
        ticks=log['tick'][a:b]
        lr=log['side'][a:b]
        forces=log['force_N'][a:b]
        face=log['pad_face_uvn_m'][a:b]
        radii=np.max(np.abs(face[:,:2]),axis=1)
        assert np.isfinite(mag).all()
        # For each side at each frame take its largest individual force vector.
        # A stable sort makes the first stored point win ties.
        peak=np.zeros_like(mag)
        if len(ticks):
            load=np.linalg.norm(forces,axis=1)
            rank=np.argsort(-load,kind='stable')
            key=2*ticks[rank].astype(int)+lr[rank]
            top=rank[np.unique(key,return_index=True)[1]]
            peak[ticks[top],lr[top]]=radii[top]
        for cutoff in [0.01,10,50,100,150,200,300,500]:
            assess=mag>cutoff
            cat=format(cutoff,'g')
            counts[cat]+=int(assess.sum())
            counts[cat+'-edge']+=int((assess & (peak>=.0079)).sum())
        for tick,side in np.argwhere(mag>200.):
            key=(rec,int(tick),int(side))
            stored=groups[key]
            assert stored
            ids=(ticks==tick)&(lr==side)
            assert len(stored)==int(ids.sum())
            np.testing.assert_allclose([c['force_uvw_N'] for c in stored],forces[ids],rtol=2e-7,atol=1e-6)
            np.testing.assert_allclose([c['surface_uvw_m'] for c in stored],face[ids],rtol=1e-6,atol=1e-9)
            np.testing.assert_allclose(stored[0]['pad_N'],log['direct_N'][i+tick,side],rtol=2e-7,atol=1e-6)
            np.testing.assert_allclose(sum(np.asarray(c['force_uvw_N']) for c in stored),
                                       stored[0]['pad_N'],rtol=1e-8,atol=2e-6)
            np.testing.assert_allclose([c['gap_m'] for c in stored],distance[a:b][ids],rtol=2e-7,atol=1e-11)
            found.add(key)
    assert found==set(groups)
    return dict(counts),gap_info


def old_coefficients(m, c):
    # All proxy pieces on the same partner body must yield the SAME material.
    g=m.geom('gripper0_finger%d_pad_collision'%(1+c['side']))
    b=m.body(c['owner']).id
    other=np.flatnonzero((m.geom_bodyid==b)&
                         (((m.geom_contype & g.conaffinity[0]) | (m.geom_conaffinity & g.contype[0]))!=0))
    assert len(other)>0
    ids=np.r_[g.id,other]
    assert m.opt.cone==mj.mjtCone.mjCONE_ELLIPTIC and m.opt.impratio==20.
    assert not m.geom_margin[ids].any() and not m.geom_gap[ids].any()
    assert (m.geom_priority[ids]==0).all() and (m.geom_solmix[ids]==1).all()
    assert (m.geom_condim[ids]<=3).all() and int(g.condim[0])==3
    assert m.geom_friction[ids,0].max()==g.friction[0]==2.
    for k in ['geom_solref','geom_solimp']:
        p=getattr(m,k)[other]
        assert (p==p[0]).all()
    time,ratio=(g.solref+m.geom_solref[other[0]])/2.
    time=max(time,2*m.opt.timestep)
    d0,d1,width,mid,power=(g.solimp+m.geom_solimp[other[0]])/2.
    assert mid==.5 and power==2
    x=min(1.,abs(c['gap_m'])/width)
    d=d0+(d1-d0)*(2*x*x if x<.5 else 1.-2*(1.-x)**2)
    weight=m.body_invweight0[g.bodyid[0],0]+m.body_invweight0[b,0]
    rn=weight*(1.-d)/d
    gain=d/(rn*(d1*time*ratio)**2)
    return dict(inv_kg=float(weight),tau_ms=time*1000.,zeta=ratio,impedance=d,
                normal_residual_gain_kg=1./rn,tangent_residual_gain_kg=m.opt.impratio/rn,
                depth_term_N_per_mm=gain/1000.,normal_velocity_gain_Ns_per_m=2./(rn*d1*time))


def inspect(c,m):
    v=np.array(c['force_uvw_N'])
    normal=2*(np.array(c['surface_uvw_m'])-c['mid_uvw_m'])/c['gap_m']
    np.testing.assert_allclose(np.linalg.norm(normal),1.,atol=1e-8,rtol=0)
    fn=normal@v
    np.testing.assert_allclose(fn,c['normal_N'],rtol=1e-8,atol=1e-8)
    ft=np.linalg.norm(v-fn*normal)
    assert fn>0 and ft<=2*fn+1e-6
    coeff=old_coefficients(m,c)
    # At the friction boundary the normal row is divided by 1 + mu^2/impratio.
    # This decomposition is for the original solve only. It is not an intervention.
    cone=bool(abs(ft/fn-2.)<1e-7)
    depth=-c['gap_m']*1000.
    gap_part=coeff['depth_term_N_per_mm']*depth/(1.2 if cone else 1.)
    return dict(profile=c['profile'],record=c['id'],tick=c['tick'],side=c['side'],partner=c['owner'],
                pad_resultant_N=np.linalg.norm(c['pad_N']),point_resultant_N=np.linalg.norm(v),
                max_abs_uv_mm=np.max(np.abs(c['surface_uvw_m'][:2]))*1000.,depth_mm=depth,
                normal_N=fn,shear_N=ft,friction_ratio=ft/fn,boundary=cone,
                **coeff,old_depth_contribution_N=gap_part,old_velocity_acceleration_and_shear_remainder_N=fn-gap_part)


def extensions():
    """The native insertion gripper is already loaded when a recording starts."""
    from kit.recorded_pads import Archive
    stats = []
    for profile in ('stock','fitted','m3l'):
        src = Archive(profile)
        keys = src.ids if profile=='m3l' else src.ids[265:]
        for name in keys:
            obs = src.get(name)
            val = np.linalg.norm(obs['direct'],axis=-1)
            assert np.isfinite(val).all() and val.shape[1]==2
            stats.append(dict(profile=profile,record=name,step_ms=22 if profile=='m3l' else 10,
                              samples=len(val),initial_N=[round(float(x),5) for x in val[0]],
                              min_N=round(float(val.min()),5),max_N=round(float(val.max()),5),
                              max_adjacent_change_N=round(float(abs(np.diff(val,axis=0)).max()),5)))
    assert len(stats)==7
    return stats


def report():
    rows=json.loads((E/'contact-extremes.json').read_text())
    a={d:archive(d,rows) for d in ('stock','fitted')}
    counts={k:v[0] for k,v in a.items()}
    assert counts['stock']['200']==63 and counts['fitted']['200']==35
    data=[]
    for rec in sorted({c['id'] for c in rows}):
        with np.load(ROOT/'reference/stock_contact/traces'/(rec+'.npz'),allow_pickle=False) as z:
            src=local_model(str(z['xml']))
        for label in ('stock','fitted'):
            selected=[c for c in rows if (c['id'],c['profile'])==(rec,label)]
            if not selected:
                continue
            xml,_=prepare_mounted(src,label)
            model=mj.MjModel.from_xml_string(xml)
            data.extend(inspect(c,model) for c in selected)
            del model
    assert len(data)==len(rows)
    summary=dict(archive_counts=counts,threshold_N=200,extensions=extensions(),positive_distance={k:v[1] for k,v in a.items()},per_profile={})
    for tag in ('stock','fitted'):
        groups=defaultdict(list)
        for row in data:
            if row['profile']==tag:
                groups[row['record'],row['tick'],row['side']].append(row)
        heavy=[max(a,key=lambda x:x['point_resultant_N']) for a in groups.values()]
        summary['per_profile'][tag]=dict(side_ticks=len(groups),contacts=sum(len(a) for a in groups.values()),
            single_contact=sum(len(a)==1 for a in groups.values()),
            largest_at_boundary=sum(q['boundary'] for q in heavy),
            largest_on_knob=sum(q['partner']=='flat_stove_1_button' for q in heavy),
            records=len(set(k[0] for k in groups)), tasks=len(set(k[0][:8] for k in groups)))
    return data,summary


if __name__=='__main__':
    data,summary=report()
    lines=[{k:format(float(v),'.10g') if isinstance(v,(np.floating,float)) else str(v)
            for k,v in row.items()} for row in data]
    base=Path(sys.argv[1]) if len(sys.argv)>1 else E
    if len(sys.argv)>1:
        with (base/'load-path.csv').open('w',newline='') as f:
            out=csv.DictWriter(f,fieldnames=list(lines[0]),lineterminator='\n')
            out.writeheader()
            out.writerows(lines)
        (base/'load-path.json').write_text(json.dumps(summary,indent=2)+'\n')
    else:
        assert summary==json.loads((E/'load-path.json').read_text())
        with (E/'load-path.csv').open() as f:
            ref=list(csv.DictReader(f))
        assert len(ref)==len(lines)
        for a,b in zip(ref,lines):
            for k in a:
                if a[k]!=b[k]:
                    np.testing.assert_allclose(float(a[k]),float(b[k]),rtol=1e-6,atol=1e-7)
    print('Checked all 530 stored records and %d extreme contact rows without motion.'%len(data))
    print(json.dumps(summary['per_profile']))
