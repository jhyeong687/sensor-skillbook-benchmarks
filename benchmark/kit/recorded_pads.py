"""Read archival contacts. No dynamics, retiming or temporal interpolation."""
from pathlib import Path
import numpy as np
from .skillbook_touch import weights

FOLDER = Path(__file__).resolve().parents[1]/'reference/setup'


def frames(kind, n, tick, side, uv, force):
    """Batch the signed three-neighbour rule without mixing pads or timestamps."""
    if uv.shape != (len(tick), 2) or force.shape != (len(tick), 3):
        raise ValueError('Unexpected archived shape')
    if not np.all((tick>=0)&(tick<n)) or not np.isin(side,(0,1)).all():
        raise ValueError('Invalid archival indices')
    out = np.zeros((n,2,77,3), dtype=np.float64)
    for start in range(0,len(tick),4096):
        a = slice(start,start+4096)
        ix,w = weights(uv[a],kind)
        np.add.at(out, (tick[a,None],side[a,None],ix), force[a,None,:]*w[...,None])
    return out.astype('<f4')


class Archive:
    """One entry per archived task. Region flags belong only to the audit viewer."""
    def __init__(self, profile, root=FOLDER):
        self.profile=profile
        if profile=='m3l':
            self.ids=['m3l_'+s for s in ('20100','20101','20102')]
            self.root=root
        else:
            path=root/{'stock':'pad-points.npz','fitted':'fitted-pad-points.npz'}[profile]
            with np.load(path,allow_pickle=False) as z:
                self.a={key:z[key] for key in z.files}
            self.ids=self.a['record_id'].tolist()

    def get(self, key):
        i=self.ids.index(key)
        if self.profile=='m3l':
            with np.load(self.root/(key[4:]+'.npz'),allow_pickle=False) as z:
                a={k:z[k] for k in z.files}
            ref=a['tile_force_N'].sum((2,3),dtype=float)
            cut=slice(None)
            reg=None
        else:
            a=self.a
            cut=slice(*a['offsets'][i:i+2])
            sample=slice(*a['frame_offsets'][i:i+2])
            ref=a['direct_N'][sample]
            reg=a['region'][sample]
        return dict(uvn=a['pad_face_uvn_m'][cut], tick=a['tick'][cut], side=a['side'][cut],
                    force=a['force_N'][cut],gap=a['other_visible_gap_mm'][cut], direct=ref, region=reg)

    def project(self,key):
        q=self.get(key)
        kind='insertion' if self.profile=='m3l' else 'panda'
        rows=frames(kind,len(q['direct']),q['tick'],q['side'],q['uvn'][:,:2],q['force'])
        return rows,q
