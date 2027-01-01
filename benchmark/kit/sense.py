"""Passive substep taps and a seven-skill delivery interface for LIBERO Panda."""
from __future__ import annotations
from collections import deque
from pathlib import Path
import numpy as np
import mujoco as mj
from scipy.signal import fftconvolve
from .optics import Thermal, Views
from .config import TAC,SND,IR

NAMES=('look_left','look_right','look_wrist','measure_depth','feel_contact','sense_heat','listen')
UNITS=('rgb8','rgb8','rgb8','uint16_mm_0_invalid','float32_N_LR_UVN','float32_apparent_degC','int16_synthetic_48000Hz')
LAYOUT = np.loadtxt(Path(__file__).with_name('layout.csv'),delimiter=',')

class Pads:
    """Taxel positions normalized to the actual collision box. No extra geometry."""
    def __init__(self,m,d):
        self.m,self.d=m,d
        self.gids=[m.geom(g).id for g in TAC['anchors']]
        self.idx={g:i for i,g in enumerate(self.gids)}
        if not all(m.geom_type[g]==mj.mjtGeom.mjGEOM_BOX for g in self.gids):
            raise ValueError('Requires the stock Panda pad boxes')
        self.grid=LAYOUT[None,:,:]*m.geom_size[self.gids][:,None,[0,2]]
        self.max_error=0.
        self.nonzero=0
    def read(self):
        d=self.d
        tax=np.zeros((2,77,3),dtype=float)
        totals=np.zeros((2,3))
        wrench=np.zeros(6)
        for k,con in enumerate(d.contact):
            for g,sign in ((con.geom1,-1.),(con.geom2,1.)):
                side=self.idx.get(g)
                if side is None:continue
                mj.mj_contactForce(self.m,d,k,wrench)
                world=sign*con.frame.reshape(3,3).T@wrench[:3]
                pos=d.geom_xpos[g]
                R=d.geom_xmat[g].reshape(3,3)
                # Compression on each pad is positive away from the other pad.
                normal=pos-d.geom_xpos[self.gids[1-side]]
                normal/=np.linalg.norm(normal)
                u=R[:,0]-normal*np.dot(R[:,0],normal)
                u/=np.linalg.norm(u)
                basis=np.array([u,np.cross(normal,u),normal])
                local=basis@world
                uv=basis[:2]@(con.pos-pos)
                r2=np.sum((self.grid[side]-uv)**2,axis=1)
                nn=np.argpartition(r2,2)[:3]
                alpha=1/(r2[nn]+TAC['smoothing_m']**2)
                tax[side,nn]+=local[None,:]*(alpha/alpha.sum())[:,None]
                totals[side]+=local
        if np.any(totals):
            self.nonzero+=1
            self.max_error=max(self.max_error,float(np.max(np.abs(tax.sum(axis=1)-totals))))
        return tax.astype('<f4')

class Sound:
    """Uncalibrated direct-path contact transient generator. Only past samples.

    Motion is simulated at 500 Hz. This synthesizes a 48 kHz waveform from the
    transient sequence, not 48 kHz contact dynamics. Positions, amplitudes and
    sound propagation are explicit, with no success flag or material ID.
    """
    def __init__(self,m,d,pos=None):
        self.m,self.d=m,d
        self.pos=np.array(SND['xyz'] if pos is None else pos,dtype=float)
        self.history=deque()
        self.wrench=np.zeros(6)
        self.prev=None
        self.tick=-96
        t=np.arange(2400)/48000.
        f,g=SND['contact_modes_hz']
        self.kernel=np.exp(-t/.009)*(np.sin(2*np.pi*f*t)+.5*np.sin(2*np.pi*g*t))
        self.push()
    def path(self,xyz):
        dx,dy,dz=self.pos-xyz
        r=float((dx*dx+dy*dy+dz*dz)**.5)
        return round(r*48000/SND['direct_sound_m_s']),SND['amplitude_reference_m']/max(SND['distance_floor_m'],r)
    def push(self):
        self.tick+=96
        # Aggregate by pair. Pick the strongest contact point of this pair as its source.
        current={}; strongest={}
        for k,c in enumerate(self.d.contact):
            if c.efc_address<0:continue
            mj.mj_contactForce(self.m,self.d,k,self.wrench)
            key=tuple(sorted((c.geom1,c.geom2)))
            v=max(0.,self.wrench[0])
            current[key]=current.get(key,0.)+v
            if v>strongest.get(key,(-1.,None))[0]:strongest[key]=(v,c.pos)
        if self.prev is not None:
            for key,v in current.items():
                jump=v-self.prev.get(key,0.)
                # Suppress numerical chatter from static surfaces.
                if jump<.02:continue
                delay,gain=self.path(strongest[key][1])
                amp=gain*min(3.,np.log1p(jump)*.29)
                self.history.append((self.tick+delay,amp))
        while self.history and self.history[0][0]<self.tick-16000:self.history.popleft()
        self.prev=current
    def read(self):
        impulses=np.zeros(160*96)
        for tick,amp in self.history:
            index=len(impulses)-self.tick+tick
            if 0<=index<len(impulses):impulses[index]+=amp
        wave=fftconvolve(impulses,self.kernel,mode='full')[:len(impulses)]
        wave=wave[-12000:]
        if self.tick<12000:wave[:12000-self.tick]=0
        return np.rint(27000*np.tanh(wave)).astype('<i2')

class Rig:
    """Call after reset. Substep observer is detached before the next reset."""
    def __init__(self,env,values=None,seed=1,views=None,legacy_pads=True):
        self.env=env
        self.sim=env.sim
        self.m,self.d=env.sim.model._model,env.sim.data._data
        if abs(self.m.opt.timestep-.002)>1e-10:raise ValueError('This profile assumes a 500 Hz solver.')
        self.views=Views(self.m,self.d) if views is None else views
        self.own_views=views is None
        self.heat=Thermal(self.m,self.d,seed=seed)
        self.heat.set_surfaces(values or {})
        self.pads=Pads(self.m,self.d) if legacy_pads else None
        self.sound=Sound(self.m,self.d)
        self.contact=deque(maxlen=25)
        self.zero=float(self.d.time)
        self.tick=0
        self.next_subpage=1
        self.thermal=self.heat.capture()
        self.heat_times=[0.,0.]
        if self.pads is not None:self.contact.append((0.,self.pads.read()))
        self.original=self.sim.step
        self.sim.step=self._step
        self.active=True
    def _instrument(self,subpage):
        pass
    def _step(self,*args,**kwargs):
        result=self.original(*args,**kwargs)
        self.tick+=1
        self.sound.push()
        if self.tick%5==0 and self.pads is not None:
            self.contact.append((self.t,self.pads.read()))
        # At 500 Hz odd subpages arrive at the first 2 ms tick >= deadline.
        page_due=self.tick*IR['chess_subpage_hz']>=500*self.next_subpage
        self._instrument(page_due)
        if page_due:
            page=(self.next_subpage-1)%2
            frame=self.heat.capture(page)
            if page==0:self.pending=self.t
            else:
                self.thermal=frame
                self.heat_times=[self.pending,self.t]
            self.next_subpage+=1
        return result
    @property
    def t(self):return self.tick*.002
    def packet(self,names,window=False):
        if not set(names)<=set(NAMES):raise ValueError('Unknown sensing skill')
        res={}
        for name in dict.fromkeys(names):
            when=self.t
            meta={}
            if name=='feel_contact':
                if self.pads is None:raise ValueError('The public tactile readout is provided by the contact adapter')
                when=self.contact[-1][0]
                val=self.contact[-1][1].copy()
                if window:
                    val=np.stack([x[1] for x in self.contact],axis=0)
                    meta.update(first_s=self.contact[0][0],rate_hz=100)
            elif name=='sense_heat':
                val=self.thermal.copy()
                when=self.heat_times[1]
                meta['pages_s']=list(self.heat_times)
            elif name=='listen':
                val=self.sound.read()
                meta.update(first_s=max(0.,when-.25),rate_hz=48000,valid_samples=min(self.tick*96,12000))
            else:
                val=self.views.read(name)
            res[name]=dict(t_s=when,age_s=round(self.t-when,6),units=UNITS[NAMES.index(name)],value=val,**meta)
        return res
    def close(self):
        if self.active:
            self.sim.step=self.original
            if self.own_views:self.views.close()
            self.active=False
    def __enter__(self):return self
    def __exit__(self,*exc):self.close()

class Skillbook:
    """A returns all, C explicit requests, E sensor requests with a motion.
    A call is an interface turn (not necessarily a model inference).
    """
    def __init__(self,rig,mode='E',window=False):
        if mode not in ('A','C','E'):raise ValueError('A/C/E required')
        self.rig=rig; self.mode=mode
        self.window=window; self.log=[]
    def begin(self):
        return self._return('start',NAMES if self.mode=='A' else [])
    def _return(self,skill,names):
        out=self.rig.packet(tuple(names),window=self.window)
        self.log.append({'skill':skill,'t':self.rig.t,'channels':list(out),
                         'nbytes':sum(z['value'].nbytes for z in out.values()),
                         'age_s':{k:z['age_s'] for k,z in out.items()}})
        return out
    def observe(self,skill):
        if skill not in NAMES:raise ValueError(skill)
        return self._return(skill,NAMES if self.mode=='A' else (skill,))
    def move(self,actions,observe_after=()):
        requested=tuple(observe_after)
        if not set(requested)<=set(NAMES) or (requested and self.mode!='E'):
            raise ValueError('Only E accepts valid observe_after requests')
        arr=np.asarray(actions,dtype=np.float64)
        if arr.ndim!=2 or arr.shape[1]!=7 or not len(arr) or not np.isfinite(arr).all() or np.abs(arr).max()>1.000001:
            raise ValueError('Expected a finite (time,7) action chunk in [-1,1]')
        from .policy import proprio
        done=False
        for a in arr:
            obs,_,done,_=self.rig.env.step(a)
            if done:break
        result=self._return('move',NAMES if self.mode=='A' else requested)
        return proprio(obs),result,bool(done)
