"""Read two saved host arrays. No MuJoCo, environment or action imports.

Run with python -m kit.contact_report DIRECTORY [--rows decomposed.csv].
The report preserves signed forces. Nothing here runs in a policy process.
"""
from pathlib import Path
import argparse
import csv
import json

import numpy as np


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def normal_terms(r):
    """MuJoCo 3.3 elliptic contact law, split into four signed terms in N.

    Only the compliant profile, for which all contacts have four dimensions.
    The state chooses the contact branch. The friction term is the norm of
    the entire weighted sliding/rotational residual, never a new normal load.
    """
    require(np.all(r['dim']==4), 'Unexpected constraint dimension')
    require(np.all((r['margin_m']==0) & (r['dist_m']<0)), 'Air gap or margin in contact')
    rn = r['R_normal']
    require(np.all(rn>0), 'Nonpositive regularization')
    pos = -r['K_normal']*r['d']*(r['dist_m']-r['margin_m'])
    vel = -r['B_normal']*r['vn_m_s']
    acc = -r['Jn_qacc']
    np.testing.assert_allclose(pos+vel, r['aref_n'], rtol=1.e-9, atol=1.e-8)
    sliding = np.column_stack([(r['Jt1_qacc']-r['aref_t1'])*r['mu1'],
                               (r['Jt2_qacc']-r['aref_t2'])*r['mu2'],
                               (r['Jrot_qacc']-r['aref_rot'])*r['torsion_m']])
    tang = np.linalg.norm(sliding, axis=1)
    mu2 = r['mu1']**2*r['R_shear1']/rn
    # mjCNSTRSTATE_SATISFIED, QUADRATIC and CONE in 3.3.0.
    state = r['state']
    require(np.isin(state,[0,1,4]).all(), 'Unexpected elliptic constraint state')
    cone = state==4
    gain = np.where(state==0, 0., 1./np.where(cone, rn*(1.+mu2), rn))
    terms = gain[:,None]*np.column_stack([pos,vel,acc,np.where(cone,tang,0.)])
    # The post-solve acceleration can differ by the solver's stopping tolerance.
    # Keep that difference as a signed column. Never reassign it to an individual term.
    return np.column_stack([terms,r['normal_N']-terms.sum(axis=1)])


def verify_pads(r, mounts, pad_ids, raw):
    """Rebuild taxel positions and signed forces from world-frame evidence.

    Deliberately does not import PhysicalPads, distribute or the online weights.
    Ordered ticks and a float32 conversion are shared parts of the format.
    """
    layout = np.loadtxt(Path(__file__).with_name('layout.csv'), delimiter=',')*.008
    ticks = r['tick'].astype(int)
    force = np.stack([r[k] for k in ('normal_N','shear1_N','shear2_N')],axis=1)
    basis = np.stack([r[k] for k in ('nx','ny','nz','t1x','t1y','t1z','t2x','t2y','t2z')],axis=1).reshape(-1,3,3)
    world = np.einsum('ij,ijk->ik',force,basis)
    midpoint = np.column_stack([r[k] for k in ('px_m','py_m','pz_m')])
    direct = np.zeros((len(raw),2,3))
    grid = np.zeros(raw.shape)
    for side,geom in enumerate(pad_ids):
        for name,sign in [('geom1',-1.),('geom2',1.)]:
            active = np.flatnonzero(r[name]==geom)
            for start in range(0,len(active),2048):
                j = active[start:start+2048]
                t = ticks[j]
                pose = mounts[t,side]
                rot = pose[:,3:].reshape(-1,3,3)
                point = midpoint[j]+.5*sign*r['dist_m'][j,None]*basis[j,0]
                # Match the specified per-row dot product order even at exact ties.
                uv = ((point-pose[:,:3])[:,None,:] @ rot)[:,0,:2]
                local = (sign*world[j,None,:] @ rot)[:,0,:]
                np.add.at(direct[:,side],t,local)
                sq = ((uv[:,None,:]-layout)**2).sum(-1)
                near = sq.argsort(kind='stable')[:,:3]
                inv = 1./(np.take_along_axis(sq,near,axis=1)+.00065**2)
                weights = inv/inv.sum(axis=1,keepdims=True)
                np.add.at(grid[:,side],(t[:,None],near),weights[:,:,None]*local[:,None,:])
    np.testing.assert_allclose(raw,grid.astype('<f4'),rtol=2.e-6,atol=1.e-6)
    mag = np.linalg.norm(direct,axis=-1)
    tick,side = map(int,np.unravel_index(mag.argmax(),mag.shape))
    delta = np.abs(direct-raw.sum(axis=2,dtype=float))
    return dict(peak_pad_N=float(mag[tick,side]),peak_side=('left','right')[side],
                peak_tick=tick,peak_available_s=tick*.002,
                max_projection_error_N=float(delta.max()))


def report(folder, rows=None):
    folder = Path(folder)
    with np.load(folder/'contact-raw.npz',allow_pickle=False) as z:
        require(str(z['kind'])=='panda' and int(z['rate_hz'])==500, 'Expected Panda pads at 500 Hz')
        raw = z['force_N']
        require(len(raw)>0 and raw.shape[1:]==(2,77,3) and np.isfinite(raw).all(), 'Invalid pad file')
        np.testing.assert_array_equal(z['tick'],np.arange(len(raw)))
        np.testing.assert_allclose(z['time_s'],np.arange(len(raw))/500.,rtol=0,atol=1.e-10)
    with np.load(folder/'contact-solver.npz',allow_pickle=False) as z:
        require(abs(float(z['dt_s'])-.002)<1.e-12, 'Wrong physics clock')
        profile = str(z['profile'])
        require(profile in ('compliant','stock','fitted'), 'Unknown profile')
        names = list(z['geom'])
        ids = [names.index('gripper0_finger%d_pad_collision'%k) for k in (1,2)]
        data, offsets, mounts, columns = z['rows'], z['offsets'], z['mounts'], z['columns']
        require(data.shape==(len(data),len(columns)) and np.isfinite(data).all(), 'Invalid constraints')
        require(len(set(columns))==len(columns) and np.isfinite(mounts).all(), 'Invalid schema or pose')
        require(mounts.shape==(len(raw),2,12), 'Inconsistent mount clock')
        require(len(offsets)==len(raw)+1 and offsets[0]==0 and offsets[-1]==len(data)
                and np.all(np.diff(offsets)>=0), 'Inconsistent constraint clock')
    r = dict(zip(columns,data.T))
    np.testing.assert_array_equal(r['tick'],np.repeat(np.arange(len(raw)),np.diff(offsets)))
    out = dict(profile=profile,samples=len(raw),constraints=len(data),
               **verify_pads(r,mounts,ids,raw))
    if profile=='compliant':
        terms = normal_terms(r)
        out['max_normal_residual_N'] = float(np.abs(terms[:,-1]).max(initial=0.))
        if rows is not None:
            with Path(rows).open('x',newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['tick','geom1','geom2','state','normal_N','gap_N','velocity_N',
                                 'acceleration_N','friction_coupling_N','residual_N'])
                for i,v in enumerate(terms):
                    writer.writerow([int(r['tick'][i]),names[int(r['geom1'][i])],
                                     names[int(r['geom2'][i])],int(r['state'][i]),
                                     r['normal_N'][i],*v])
    elif rows is not None:
        raise ValueError('The term breakdown requires the compliant profile')
    return out


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    cli.add_argument('--rows',type=Path)
    opts = cli.parse_args()
    print(json.dumps(report(opts.folder,opts.rows),indent=2,allow_nan=False))
