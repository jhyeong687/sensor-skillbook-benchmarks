"""Static check of original definitions and the optional secondary collision model."""
import sys,json,gc,re
from pathlib import Path
import numpy as np
import mujoco as mj
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
from kit.bench import ROOT,states,BOWLS
from kit.scenes import conditions,surfaces
from kit.lab.plant import scenario
from kit.alignment import local_model
from kit.contact_mount import instrument
from kit.fitted_geometry import fitted,assert_unchanged
from kit.wrench import GripperResultants


def conditions_match():
    # All 130 original tasks must provide at least 50 declared states.
    catalog=json.loads((HERE/'catalog.json').read_text())
    for r in catalog:
        a=states(r['task'],r['suite'])
        assert len(a)>=50 and np.isfinite(a[:50]).all(),r['id']
    assert len(catalog)==130
    print('130 tasks, 50 public layout indices each')
    scenes=[]
    for goal,key in enumerate(BOWLS):
        text=(ROOT/'bddl_files/libero_90'/(key+'.bddl')).read_text()
        assert re.findall(r'\(On (akita_black_bowl_\d+) plate_1\)',text.split('(:goal')[-1])==[f'akita_black_bowl_{goal+1}']
        scenes.append(text.split('(:regions')[1].split('(:obj_of_interest')[0] +
                      text.split('(:init')[1].split('(:goal')[0])
        for i in range(50):
            temps=conditions(i)
            assert 35 <= temps[0] < 40 and 10 <= min(temps) < 15 and 21 <= np.median(temps) < 24
            assignment=surfaces(np.roll(temps,goal))
            assert max(assignment,key=lambda k:assignment[k][0])==f'akita_black_bowl_{goal+1}_main'
    assert len(set(scenes))==1
    print('Heat: 50 x 3 synthetic temperatures mapped to BDDL bowl goals')
    sig=[]
    for goal in (0,1):
        bddl=(HERE/f'kit/lab/assay_{goal}.bddl').read_text()
        sig.append(bddl.split('(:goal')[0])
        assert '(On sample_cell_%d meter_dock_1)'%(goal+1) in bddl.split('(:goal')[-1]
    assert sig[0]==sig[1]
    for seed in [321,322,323,324,325,442,443,444,445]:
        a, *u=scenario(seed,0)
        b, *v=scenario(seed,1)
        assert u==v and np.array_equal(a,b[::-1])
        assert np.argmin(abs(a-22))==0 and np.argmin(abs(b-22))==1
    print('Lab: target permutation does not change the initial reaction parameters')


def check_fitted():
    done=[]
    for p in sorted((HERE/'reference/stock_contact/traces').glob('task_*_demo_00.npz')):
        with np.load(p,allow_pickle=False) as z:
            xml=local_model(str(z['xml']))
        raw=mj.MjModel.from_xml_string(xml)
        candidate,stats=fitted(xml)
        model=mj.MjModel.from_xml_string(instrument(candidate))
        assert model.nsite==raw.nsite+4
        assert_unchanged(raw,model)
        GripperResultants(model,mounted=True)
        done.append((p.stem,stats['colliders']))
        del model,raw
        if len(done)%15==0:
            gc.collect()
            print(len(done),'fitted variants checked',flush=True)
    assert len(done)==130
    print('130 optional variants statically compiled. No environment, data or actions.')


if __name__=='__main__':
    if not __debug__:
        sys.exit('Run without -O')
    conditions_match()
    if sys.argv[1:]==['--fitted']:
        check_fitted()
