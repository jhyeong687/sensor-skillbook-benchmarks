"""Re-measure shortest distances from saved object-side points to triangle surfaces.

Optional libigl dependency. Compiles only static MjModel definitions, no MjData.
No action commands or collision solver calls. Use the Panda Python environment.
"""
import json
from pathlib import Path
import sys

import igl
import mujoco as mj
import numpy as np

K=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(K))
from kit.alignment import local_model
from kit.contact_surface import SHAPES
from kit.registration import catalog
from kit.recorded_pads import FOLDER,Archive


def visible(m,b):
    for j in np.flatnonzero((m.geom_bodyid==b)&(m.geom_group==1)):
        material=m.geom_matid[j]
        if (m.mat_rgba[material,3] if material>=0 else m.geom_rgba[j,3])<=.001:continue
        mat=np.empty(9)
        mj.mju_quat2Mat(mat,m.geom_quat[j])
        kind=SHAPES[int(m.geom_type[j])]
        v=f=None
        if kind=='mesh':
            i=m.geom_dataid[j]
            start=m.mesh_vertadr[i];a=m.mesh_faceadr[i]
            v=m.mesh_vert[start:start+m.mesh_vertnum[i]].astype('d')
            f=m.mesh_face[a:a+m.mesh_facenum[i]].copy()
        yield kind,m.geom_pos[j].copy(),mat.reshape(3,3),m.geom_size[j].copy(),v,f


def distance(points,parts):
    best=np.full(len(points),np.inf)
    for kind,pos,rot,r,vert,tri in parts:
        p=np.ascontiguousarray((points-pos)@rot)
        if kind=='mesh':
            d=np.sqrt(igl.point_mesh_squared_distance(p,vert,tri)[0])
        elif kind=='capsule':
            p[:,2]-=np.clip(p[:,2],-r[1],r[1])
            d=abs(np.linalg.norm(p,axis=1)-r[0])
        elif kind=='sphere':
            d=abs(np.linalg.norm(p,axis=1)-r[0])
        elif kind in ('box','cylinder'):
            q=abs(p)-r if kind=='box' else np.column_stack([np.linalg.norm(p[:,:2],axis=1)-r[0],abs(p[:,2])-r[1]])
            d=abs(np.linalg.norm(np.maximum(q,0.),axis=1)+np.minimum(q.max(1),0.))
        else:raise ValueError(kind)
        best=np.minimum(best,d)
    return best*1000.


def collect(needed):
    table=catalog()['bodies']
    surfaces={}
    lab=mj.MjModel.from_xml_path(str(K/'kit/lab/sample_cell.xml'))
    surfaces[table['sample_cell_1_main']]=list(visible(lab,lab.body('object').id))
    records=json.loads((FOLDER/'registered-models.json').read_text())
    for key,_,_,_,_,owners,_ in records:
        ids={table[n] for n in owners}&needed-set(surfaces)
        if not ids:continue
        with np.load(K/f'reference/stock_contact/traces/{key}.npz',allow_pickle=False) as z:
            model=mj.MjModel.from_xml_string(local_model(str(z['xml'])))
        for n in owners:
            if table[n] in ids:surfaces[table[n]]=list(visible(model,model.body(n).id))
        del model
    assert needed<=surfaces.keys()
    return surfaces


def run():
    readers=[Archive('stock'),Archive('fitted')]
    needed=set().union(*(set(x.a['other_hashes']) for x in readers))
    models=collect(needed)
    n=0
    for arc in readers:
        data=arc.a;idx=data['other_index']
        saved=data['other_visible_gap_mm']
        assert np.array_equal(saved>=0,idx>=0)
        err=0.
        for i,label in enumerate(data['other_hashes']):
            a=idx==i
            got=distance(data['other_local_m'][a],models[label])
            diff=float(abs(got-saved[a]).max())
            if not np.isfinite(diff) or diff>5.e-5:raise ValueError((label,diff))
            err=max(err,diff);n+=int(a.sum())
        print(arc.profile,int((idx>=0).sum()),'external rows. Maximum absolute distance error (mm)',err,flush=True)
    for code in ('20100','20101','20102'):
        with np.load(FOLDER/f'm3l_{code}.npz',allow_pickle=False) as geom,np.load(FOLDER/f'{code}.npz',allow_pickle=False) as rec:
            parts=[]
            for i,o in enumerate(json.loads(str(geom['spec']))):
                parts.append((o['kind'],o['origin'],o['rotation'],o['r'],geom['v'+str(i)].astype('d'),geom['f'+str(i)].astype('i4')))
            got=distance(rec['other_local_m'],parts)
            np.testing.assert_allclose(got,rec['other_visible_gap_mm'],rtol=0.,atol=1.e-6)
            n+=len(got)
    print(n,'surface distances rechecked. No simulation.')


if __name__=='__main__':run()
