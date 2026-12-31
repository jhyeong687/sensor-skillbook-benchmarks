"""A LIBERO Kitchen add-on. Plant dynamics are synthetic and dimensionless."""
from pathlib import Path
import numpy as np
from ..bench import init, make
HERE=Path(__file__).resolve().parent
def register():
    init()
    from . import objects
def build(target=0,seed=321):
    register()
    if target not in (0,1): raise ValueError(target)
    from .design import arena
    env=make(scene_xml=arena(),seed=seed,bddl_file_name=str(HERE/f'assay_{target}.bddl'))
    from .camera import tune
    tune(env.sim.model._model)
    return env
def start(env,seed=321):
    # New BDDL tasks use seeded placement, not official pruned states.
    env.seed(seed)
    obs=env.env.reset()
    # robosuite 1.4 resets the joint state but keeps this incremental command.
    # Restore the same command as in a newly constructed Panda for every case.
    env.env.robots[0].gripper.current_action=np.zeros(1)
    for _ in range(15):
        obs,_,done,_=env.step(np.r_[np.zeros(6),-1.])
        if done:raise RuntimeError('Bad initial placement')
    return obs
