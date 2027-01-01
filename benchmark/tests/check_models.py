"""Compile model definitions only. No data, forward dynamics, episode or env is created."""
import os,sys,json,gc
from pathlib import Path
K=Path(__file__).resolve().parents[1]
os.environ.setdefault('SKILLBOOK_WORK',str(K/'cache'))
sys.path.insert(0,str(K))
from kit.alignment import local_model
from kit.contact_mount import instrument,FACES,WRIST
from kit.pad_window import PhysicalPads
from kit.fitted_geometry import fitted, assert_unchanged
from kit.registration import verify_registration
import mujoco as mj,numpy as np
def reject(operation):
    try:
        operation()
    except ValueError:
        return
    raise AssertionError('Invalid mount or geometry accepted')


def guards(a,b,c,owners):
    # Work on throwaway static models, never on an episode.
    l=b.site(FACES[0])
    org=l.pos.copy()
    l.pos[0]+=.0001
    reject(lambda:PhysicalPads(b))
    l.pos[:]=org
    quat=l.quat.copy()
    l.quat[:]=[1,0,0,0]
    reject(lambda:PhysicalPads(b))
    l.quat[:]=quat
    PhysicalPads(b)
    for owner in owners:
        body=a.body(owner).id
        ids=np.flatnonzero((a.geom_bodyid==body)&(a.geom_group==1))
        if len(ids):
            a.geom_pos[ids,2]+=.0001
            reject(lambda:verify_registration(a,c))
            a.geom_pos[ids,2]-=.0001
            verify_registration(a,c)
            return
    raise AssertionError('No visual geometry available for negative test')


rows=[]
for f in sorted((K/'reference/stock_contact/traces').glob('task_*_demo_00.npz')):
    with np.load(f) as z: xml=local_model(str(z['xml']))
    a=mj.MjModel.from_xml_string(xml)
    b=mj.MjModel.from_xml_string(instrument(xml))
    assert a.nsite+2==b.nsite
    for attr in ['geom_pos','geom_size','geom_quat','geom_friction','geom_type','geom_contype','geom_conaffinity','body_mass','body_pos','body_quat','body_inertia','qpos0','jnt_range','actuator_gainprm','cam_fovy','cam_pos','cam_quat','dof_damping','geom_solref']:
        assert np.array_equal(getattr(a,attr),getattr(b,attr)),(f.name,attr)
    for key in [*FACES,WRIST]:assert b.site(key).id>=0
    PhysicalPads(b)
    candidate,stats=fitted(xml)
    c=mj.MjModel.from_xml_string(instrument(candidate))
    assert c.nsite==b.nsite
    PhysicalPads(c)
    assert_unchanged(a,c)
    gap=verify_registration(a,c)
    assert c.ngeom-b.ngeom==stats['colliders']+2
    assert stats['colliders']>0
    for key in ('agentview','robot0_eye_in_hand'):assert b.camera(key).id>=0
    if not rows:guards(a,b,c,stats["bodies"])
    rows.append([f.stem,int(a.nsite),int(b.nsite),int(b.ngeom),int(stats["colliders"]),sorted(stats["bodies"]),gap])
    del a,b,c
    if len(rows)%10==0:print(len(rows),'models verified',flush=True);gc.collect()
assert len(rows)==130
stored=json.loads((K/'reference/setup/registered-models.json').read_text())
assert [r[:6] for r in rows]==[r[:6] for r in stored]
np.testing.assert_allclose([r[6] for r in rows],[r[6] for r in stored],rtol=0,atol=1e-7)
if len(sys.argv)==2:
    Path(sys.argv[1]).write_text(json.dumps(rows))
print('130 static triples verified. No MjData or dynamics.')
