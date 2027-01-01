"""Optional CPU verifier for --all-pixels. Never imported by the sensor.

Compile only the loop in grid.c, against the installed MuJoCo headers and
library. Each pixel still uses one independent call to mj_ray. All arrays
are written into caller-owned buffers. No compiled artifact is distributed.
"""
import ctypes as ct
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np


class RayGrid:
    def __init__(self, mj, shape, group):
        if mj.__version__ != "3.3.0":
            raise RuntimeError("Use the pinned Panda version of MuJoCo")
        folder = Path(mj.__file__).resolve().parent
        mac = sys.platform == 'darwin'
        lib = folder / ('libmujoco.3.3.0.dylib' if mac else 'libmujoco.so.3.3.0')
        if not lib.is_file():
            raise FileNotFoundError(lib)
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'grid.so'
            subprocess.run(['cc', '-dynamiclib' if mac else '-shared', '-O3', '-fPIC',
                            '-I'+str(folder/'include'), '-Wl,-rpath,'+str(folder),
                            str(Path(__file__).with_name('grid.c')), str(lib),
                            '-lm', '-o', str(path)], check=True)
            self.library = ct.CDLL(str(path))
        self.fn = self.library.compare_z
        p, i = ct.c_void_p, ct.c_int
        self.fn.argtypes = [p,p,i,i,i,p,p,p]
        self.fn.restype = None
        self.group = np.require(group, dtype='u1', requirements='C')
        if self.group.shape != (6,):
            raise ValueError('Expected the six MuJoCo rendering groups')
        self.z = np.empty(shape, dtype=np.float64)
        self.ids = np.empty(shape, dtype=np.int32)

    def __call__(self, model, data, camera):
        h,w = self.z.shape
        self.fn(model._address, data._address, camera, w, h,
                self.group.ctypes.data, self.z.ctypes.data, self.ids.ctypes.data)
        return self.z, self.ids
