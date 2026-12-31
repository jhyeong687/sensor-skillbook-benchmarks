"""Build the separate, namespaced MuJoCo 3.3 tactile plugin against the local wheel.
Wheel libraries and all LIBERO files remain untouched.
"""
from pathlib import Path
import platform,os,hashlib,subprocess,tempfile,shutil,sys
from functools import lru_cache
import mujoco as mj
HERE=Path(__file__).resolve().parents[1]
ROOT=HERE/'sensors'/'src'
def build():
    if mj.__version__!='3.3.0':raise RuntimeError('Use the bundled Python 3.11 / MuJoCo 3.3.0 profile')
    dist=Path(mj.__file__).resolve().parent
    cc=os.environ.get('CXX') or shutil.which('clang++') or shutil.which('g++') or shutil.which('c++')
    key=hashlib.sha256((ROOT/'touch_grid.cc').read_bytes()+(ROOT/'touch_grid.h').read_bytes()+
                       str(dist).encode()+platform.machine().encode()+sys.platform.encode()).hexdigest()[:14]
    lib=next(dist.glob('libmujoco.3.3.0.dylib' if sys.platform=='darwin' else 'libmujoco.so.3.3.0'))
    where=Path(os.environ.get('SKILLBOOK_WORK',HERE/'cache'))/'sensor'
    where.mkdir(exist_ok=True,parents=True)
    target=where/('skillbook_grid_'+key+('.dylib' if sys.platform=='darwin' else '.so'))
    if target.is_file():return target
    if not cc:raise RuntimeError('C++17 compiler required for optional native plugin. Direct taxels work without a compiler.')
    with tempfile.TemporaryDirectory(dir=where) as t:
        tmp=Path(t)/target.name
        cmd=[cc,'-std=c++17','-fPIC','-O2','-fvisibility=hidden','-I'+str(dist/'include'),str(ROOT/'touch_grid.cc'),
              '-dynamiclib' if sys.platform=='darwin' else '-shared',str(lib),'-Wl,-rpath,'+str(dist),'-o',str(tmp)]
        if sys.platform=='darwin':cmd.append('-Wl,-headerpad_max_install_names')
        subprocess.run(cmd,check=True)
        if sys.platform=='darwin':
            # Use an absolute path only in this local, regenerable binary.
            subprocess.run(['install_name_tool','-change','@rpath/mujoco.framework/Versions/A/'+lib.name,str(lib),str(tmp)],check=True)
            subprocess.run(['codesign','--force','-s','-',str(tmp)],check=True)
        tmp.replace(target)
    return target
@lru_cache(maxsize=1)
def load():
    path=build()
    mj.mj_loadPluginLibrary(str(path))
    return path
if __name__=='__main__':print(load())
