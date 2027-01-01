"""Extra Panda tactile formats for the bridge. IDs and partner categories stay private."""
from .surface_stream import choose as grid_select
from .contact_surface import extract
from .tactile import Buffer
import numpy as np
class PadForces(Buffer):
    def __init__(self):
        super().__init__('Panda pads, simulated net force over each collision box',1,100,'side[L,R],component[U,V,N]')
    def record(self,tick,pairs):
        f=np.zeros((2,3))
        for p in pairs:f[p['side']]+=p['load']
        self.append(tick*.002,f[:,None,None,:],f.astype('<f4'))
    def packet(self,t,now=None,**opts):
        x=super().packet(t,now,**opts)
        x.update(format='pad_force',units='N',fields=['U_N','V_N','normal_N'],sides=['L','R'],
            convention='Synthetic contact force summed over all faces of each pad collision box. Includes mutual contact. No housing or partner identity. No material calibration.')
        return x
def record(episode,tick,grid):
    pairs=extract(grid.m,grid.d,episode.surface.ids)
    if not getattr(episode,'contract',False) or episode.touch_format=='optical':
        episode.surface.record(tick,pairs)
    episode.pad_force.record(tick,pairs)
    episode.wrench.push(tick,grid)
    archive=getattr(episode,'contact_archive',None)
    if archive is not None:archive.add(episode.wrench,episode.pad_force)
def choose(observer,r,options):
    from .contact_readout import ContactReadout
    kind=options.get('format')
    if kind in ('link_force','optical') or (kind=='pad_force' and getattr(r,'contract',False)):
        return ContactReadout(r,kind),options
    if kind=='pad_force':
        return r.pad_force,{**options,'format':'raw'}
    return grid_select(observer,r,options)
