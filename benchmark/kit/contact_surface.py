"""Read-only mirror of the colliding geometry at a Panda pad.
Forces stay in the original solver. No impulse is integrated by this module.
"""
from pathlib import Path
import numpy as np
import mujoco as mj
import json
from .config import TAC
SHAPES={int(getattr(mj.mjtGeom,'mjGEOM_'+name.upper())):name for name in ('plane','sphere','capsule','cylinder','box','ellipsoid','mesh')}
def pad_pose(m,d,pid,other):
    p=d.geom_xpos[pid]
    n=p-d.geom_xpos[other]
    n=n/np.linalg.norm(n)
    v=d.geom_xmat[pid].reshape(3,3)[:,0].copy()
    u=v-n*(n@v)
    u/=np.linalg.norm(u)
    return p,np.column_stack([u,np.cross(n,u),n])
def extract(m,d,ids):
    """Private sensor inputs. Do not expose these transforms in an observation."""
    w=np.zeros(6);pairs={}
    for i,c in enumerate(d.contact):
        if c.efc_address<0:continue
        for pad,geom,s in ((c.geom1,c.geom2,-1),(c.geom2,c.geom1,1)):
            if pad not in ids or geom<0:continue
            k=ids.index(pad)
            if (k,geom) not in pairs:
                p,R=pad_pose(m,d,pad,ids[1-k])
                pairs[k,geom]=dict(side=k,kind=SHAPES.get(int(m.geom_type[geom]),'unsupported'),
                    radius=m.geom_size[geom].copy(),rel_p=R.T@(d.geom_xpos[geom]-p),
                    rel_R=R.T@d.geom_xmat[geom].reshape(3,3),basis=R,load=np.zeros(3),at=[],
                    self_contact=bool(geom in ids),name=m.geom(geom).name)
            t=pairs[k,geom];mj.mj_contactForce(m,d,i,w)
            v=s*t['basis'].T@c.frame.reshape(3,3).T@w[:3]
            t['load']+=v
            t['at'].append(np.r_[t['basis'].T@(c.pos-d.geom_xpos[pad]),v,c.dist])
    return list(pairs.values())
def record(src,dest):
    from .bridge import Episode
    src=Path(src);dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    z=np.load(src/'policy_replay.npz')
    observations=[]
    with Episode('lab','E',touch_backend='grid16') as e:
        m,d=e.observer.g.m,e.observer.g.d
        ids=[m.geom(g).id for g in TAC['anchors']]
        for k,id in enumerate(ids):
            assert np.allclose(m.geom_size[id],[.008,.004,.008])
            p,R=pad_pose(m,d,id,ids[1-k])
            assert abs(R-e.observer.g.sites[k].xmat.reshape(3,3)).max()<1e-10
        def save(tick,g,x):
            assert tick==5*len(observations)
            observations.append(extract(m,d,ids))
        e.observer.tap=save;save(0,None,None)
        e.handle(dict(op='begin'))
        e.handle(dict(op='move',actions=z['actions'].tolist()))
        response,_=e.handle(dict(op='finish',estimate=4))
        r=json.loads((src/'grid/grid_lab.json').read_text())
        assert response['success'] and e.score['end_sha']==r['end_sha'] and e.score['action_sha']==r['action_sha']
    assert len(observations)==2571
    rows=[];counts=[];direct=np.zeros((len(observations),2,3))
    for j,obs in enumerate(observations):
        counts.append(len(obs))
        for pair in obs:
            direct[j,pair['side']]+=pair['load']
            pair['step']=j;pair['deepest']=min(q[-1] for q in pair['at'])
            pair['ncontacts']=len(pair['at'])
            rows.append(pair)
    ref=np.load(src/'grid/lab_grid.npz')['grid'].sum((2,3))
    err=np.max(abs(direct-ref))
    assert err<1e-6,err
    v={k:np.stack([r[k] for r in rows]) for k in rows[0] if k not in ['at','basis']}
    v['offset']=np.cumsum([0,*counts]);v['hits']=np.vstack([r['at'] for r in rows])
    np.savez_compressed(dest/'surface_geometry.npz',**v)
    for name in set(v['name']):
        keep=v['name']==name
        print(name,keep.sum(),set(v['kind'][keep]),np.quantile(-1000*v['deepest'][keep],[0,.1,.5,.9,1]),v['radius'][keep][0])
    print('direct force N',err,'maximum pairs per step',max(counts),'external steps',np.unique(v['step'][~v['self_contact']]).size)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--src',default='reference');p.add_argument('--out',default='runs/grid')
    x=p.parse_args();record(x.src,x.out)
