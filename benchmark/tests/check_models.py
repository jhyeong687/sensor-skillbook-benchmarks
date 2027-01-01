"""Compile model definitions only. No data, forward dynamics, episode or env is created."""
import os,sys,json,gc
from pathlib import Path
K=Path(__file__).resolve().parents[1]
os.environ.setdefault('SKILLBOOK_WORK',str(K/'cache'))
sys.path.insert(0,str(K))
from kit.alignment import local_model
from kit.contact_mount import instrument,ROOTS,FACES,WRIST
from kit.wrench import GripperResultants
import mujoco as mj,numpy as np
rows=[]
for f in sorted((K/'reference/stock_contact/traces').glob('task_*_demo_00.npz')):
    with np.load(f) as z: xml=local_model(str(z['xml']))
    a=mj.MjModel.from_xml_string(xml)
    b=mj.MjModel.from_xml_string(instrument(xml))
    assert a.nsite+4==b.nsite
    for attr in ['geom_pos','geom_size','geom_quat','geom_friction','geom_type','geom_contype','geom_conaffinity','body_mass','body_pos','body_quat','body_inertia','qpos0','jnt_range','actuator_gainprm','cam_fovy','cam_pos','cam_quat','dof_damping','geom_solref']:
        assert np.array_equal(getattr(a,attr),getattr(b,attr)),(f.name,attr)
    for key in [*ROOTS,*FACES,WRIST]:assert b.site(key).id>=0
    observer=GripperResultants(b,mounted=True)
    for key in ('agentview','robot0_eye_in_hand'):assert b.camera(key).id>=0
    rows.append([f.stem,int(a.nsite),int(b.nsite),int(b.ngeom)])
    del a,b,observer
    if len(rows)%10==0:print(len(rows),'models verified',flush=True);gc.collect()
assert len(rows)==130
if len(sys.argv)==2:
    Path(sys.argv[1]).write_text(json.dumps(rows))
print('130 static pairs verified. No MjData or dynamics.')
