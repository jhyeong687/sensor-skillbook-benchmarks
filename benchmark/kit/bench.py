"""Read the upstream LIBERO tasks and their published initial states."""
from __future__ import annotations
import io, json, os, pickle, sys, zipfile, codecs
from pathlib import Path
import numpy as np

REV = "8f1084e3132a39270c3a13ebe37270a43ece2a01"
HERE = Path(__file__).resolve().parent
SOURCE = Path(os.environ.get("LIBERO_SRC", HERE.parent / "ext" / ("LIBERO-" + REV))).resolve()
ROOT = SOURCE / "libero" / "libero"
LOCAL = Path(os.environ.get("SKILLBOOK_WORK", HERE.parent / "cache")).resolve()
LOCAL.mkdir(exist_ok=True,parents=True)
os.environ["LIBERO_CONFIG_PATH"]=str(LOCAL/"config")
for key,leaf in (("MPLCONFIGDIR","mpl"),("NUMBA_CACHE_DIR","numba")):
    os.environ.setdefault(key,str(LOCAL/leaf))
sys.path.insert(0,str(SOURCE))
os.environ.setdefault("OMP_NUM_THREADS","1")
os.environ.setdefault("OPENBLAS_NUM_THREADS","1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS","1")
import mujoco as mj

BOWLS = [
    "KITCHEN_SCENE2_put_the_black_bowl_at_the_front_on_the_plate",
    "KITCHEN_SCENE2_put_the_middle_black_bowl_on_the_plate",
    "KITCHEN_SCENE2_put_the_black_bowl_at_the_back_on_the_plate",
]
def init():
    if not (ROOT/'envs').exists(): raise FileNotFoundError(ROOT)
    folder=LOCAL/"config"
    folder.mkdir(parents=True,exist_ok=True)
    params = dict(benchmark_root=str(ROOT),bddl_files=str(ROOT/'bddl_files'),init_states=str(ROOT/'init_files'),datasets=str(LOCAL),assets=str(ROOT/'assets'))
    tmp=folder/f"config-{os.getpid()}.tmp"
    tmp.write_text(json.dumps(params))
    tmp.replace(folder/'config.yaml')
    import robosuite
    from libero.libero.envs.env_wrapper import ControlEnv
    return ControlEnv

class StateReader(pickle.Unpickler):
    # LIBERO's pruned_init files are PyTorch zip containers of numeric ndarrays.
    def find_class(self,module,name):
        permitted={('numpy.core.multiarray','_reconstruct'):np.core.multiarray._reconstruct,
                   ('numpy','ndarray'):np.ndarray,('numpy','dtype'):np.dtype,
                   ('_codecs','encode'):codecs.encode}
        if (module,name) not in permitted: raise pickle.UnpicklingError((module,name))
        return permitted[module,name]

def states(task,suite="libero_90"):
    path=ROOT/'init_files'/suite/(task+'.pruned_init')
    with zipfile.ZipFile(path) as fh:
        member,=[i for i in fh.namelist() if i.endswith('/data.pkl')]
        arr=StateReader(io.BytesIO(fh.read(member))).load()
    assert isinstance(arr,np.ndarray) and arr.ndim==2 and np.isfinite(arr).all() and arr.dtype==np.float64
    return arr

def make(task=BOWLS[0],suite='libero_90',seed=123,**extra):
    path=ROOT/'bddl_files'/suite/(task+'.bddl')
    ControlEnv=init()
    np.random.seed(seed)
    config = dict(bddl_file_name=str(path), use_camera_obs=False,has_renderer=False,has_offscreen_renderer=False,
                  hard_reset=False,control_freq=20, horizon=1000)
    config.update(extra)
    env=ControlEnv(**config)
    env.seed(seed)
    return env

def reset(env,state,seed=123,settle=10):
    env.seed(seed)
    # Use the underlying reset so upstream's loop cannot mask unexpected exceptions.
    env.env.reset()
    # Clear the persistent Panda gripper velocity command between episodes.
    env.env.robots[0].gripper.current_action=np.zeros(1)
    obs=env.set_init_state(state.copy())
    for _ in range(settle):
        obs,_,done,_=env.step(np.array([0.,0.,0.,0.,0.,0.,-1.]))
        if done: raise RuntimeError("Unexpected success in settling")
    return obs
