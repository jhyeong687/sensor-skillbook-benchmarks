"""Judge-side instrument. No task flags, probe values or IDs are policy inputs.
Simulated heat is an abstract discrete process, not a chemistry solver.
"""
from __future__ import annotations
from collections import deque
import numpy as np
from ..sense import Rig
from ..config import SND,IR

def scenario(seed,target):
    # Independent of unknown endpoint. A warm or cool distractor and an equilibrated sample.
    gen=np.random.default_rng(1442+seed)
    bad=gen.uniform(33.,38.) if seed%2 else gen.uniform(9.,13.)
    temps=np.zeros(2)
    temps[target]=gen.uniform(21.65,22.35)
    temps[1-target]=bad
    return temps,gen.uniform(62.,73.),gen.uniform(.22,.44),gen.uniform(55.,95.)
    
def surfaces(values):
    return {f'sample_cell_{i+1}_main':(float(v),IR["surface_epsilon"]) for i,v in enumerate(values)}
class Plant:
    def __init__(self,env,seed,target,endpoint):
        self.env=env
        self.m=env.sim.model._model
        self.d=env.sim.data._data
        self.target,self.endpoint=target,endpoint
        self.T,self.Q,self.tau_skin,self.tau_loss=scenario(seed,target)
        self.wall=self.T.copy()
        self.cell=[self.d.body(f'sample_cell_{i+1}_main') for i in (0,1)]
        self.disk=self.m.geom('meter_dock_1_disk').id
        self.barrels=[self.m.geom(f'sample_cell_{i+1}_barrel').id for i in range(2)]
        self.button=self.m.geom('meter_dock_1_button').id
        self.dock=self.d.body('meter_dock_1_main')
        self.joints=[self.d.joint('meter_dock_1_'+s) for s in ('reach','dip','stroke')]
        self.events=[];self.frames=[];self.ready=None;self.which=-1;self.locked=False
        self.is_pressed=False;self.stroke_max=0.;self.lost=False
        self.prev_ok=False;self.stable=0.;self.time=0.;self.count=0;self.failed=0
        self.max_force=0.;self.mean_force=0.;self.loads=deque(maxlen=20)
        self.strain=0.;self.motion_start=None;self.collision=False
    def drive(self,t):
        # A servo on the auxiliary carriage translates, then lowers the probe.
        elapsed=-1 if self.ready is None else t-self.ready
        def ramp(z):
            a=min(1,max(0,z))
            return a*a*(3-2*a)
        for j,ref in zip(self.joints[:2],(.098*ramp(elapsed/.52),.055*ramp((elapsed-.55)/.42))):
            j.qfrc_applied[0]=470*(ref-j.qpos[0])-12*j.qvel[0]
    def update(self,t,heat,contact,subpage):
        self.time=t
        self.T+=(22.-self.T)*(.002/self.tau_loss)
        self.wall+=(self.T-self.wall)*(.002/self.tau_skin)
        # The true contact and position checks stay behind the scoring boundary.
        stroke=float(self.joints[2].qpos[0])
        self.stroke_max=max(self.stroke_max,stroke)
        if stroke<.003:self.is_pressed=False
        if contact is not None:
            load=float(np.max(contact[:,:,2].sum(1)))
            self.max_force=max(load,self.max_force);self.loads.append(load)
            self.mean_force=max(self.mean_force,sum(self.loads)/20)
            disc=False
            physical=[]
            for c in self.d.contact:
                if c.efc_address<0:continue
                if c.geom1==self.disk:physical.append(c.geom2)
                elif c.geom2==self.disk:physical.append(c.geom1)
            for i,cell in enumerate(self.cell):
                if self.barrels[i] not in physical:continue
                if (np.linalg.norm(cell.xpos[:2]-self.dock.xpos[:2])<.012
                    and cell.xmat[8]>.985 and .949<cell.xpos[2]<.965):
                    disc=True
                    self.which=i
            gripper=self.d.body('gripper0_rightfinger').xpos
            clear=np.linalg.norm(gripper[:2]-self.dock.xpos[:2])>.085
            if disc and clear:self.stable+=.01
            else:self.stable=0.
            if self.ready is None and self.stable>.12:self.ready=t
            if self.ready is not None and not disc:self.lost=True
            self.locked=disc and self.ready is not None and self.joints[0].qpos[0]>.095 and self.joints[1].qpos[0]>.052 and not self.lost
        if stroke>.008 and not self.is_pressed:
            self.is_pressed=True
            # A reset or a simulated command alone must never dispense an aliquot.
            touched=any(self.button in (c.geom1,c.geom2) and c.efc_address>=0 for c in self.d.contact)
            if not self.locked or not touched:self.failed+=1
            else:
                self.count+=1
                j=self.which
                C=20.+self.count-1.
                heat_term=self.Q if self.count<=self.endpoint else 0.
                self.T[j]=(C*self.T[j]+22.+heat_term)/(C+1.)
                self.events.append(dict(t=round(t,3),dose=self.count,bulk=round(self.T[j],4)))
        if subpage:
            heat.set_surfaces(surfaces(self.wall))
    def score(self,estimate):
        seated=bool(self.env.check_success())
        return dict(actual_doses=self.count,invalid_presses=self.failed,first_ready_s=self.ready,
                    plunger_mm=round(self.stroke_max*1000,3),peak_N=round(self.max_force,3),
                    peak_200ms_N=round(self.mean_force,3),sustained_ok=int(self.mean_force<=12.),
                    docked=int(seated),locked=int(self.locked),lost=int(self.lost),
                    exact=int(estimate==self.endpoint),
                    endpoint_ok=int(self.count==self.endpoint+1 and estimate==self.endpoint),
                    success=int(seated and self.which==self.target and self.locked and not self.is_pressed and self.failed==0
                                and self.mean_force<=12. and self.count==self.endpoint+1 and estimate==self.endpoint))
class LabRig(Rig):
    """Couples instrument dynamics to the lab task. The stock Rig is passive."""
    def __init__(self,env,seed,target,endpoint,views,*,window=None):
        self.pad_window=window
        self.plant=Plant(env,seed,target,endpoint)
        super().__init__(env,surfaces(self.plant.wall),seed=seed+2152,views=views,legacy_pads=window is None)
        self.sound=ButtonMic(self.sound,self.plant)
    def _step(self,*a,**kw):
        self.plant.drive(self.t)
        return super()._step(*a,**kw)
    def _instrument(self,subpage):
        # The judge retains its 100 Hz schedule, even when no channel was requested.
        # Its Z sums come from the same mounted pads as the 500 Hz sensor.
        force=None
        if self.tick%5==0:
            if self.pad_window is None:
                force=self.contact[-1][1]
            else:
                if self.pad_window.tick!=self.tick:
                    raise RuntimeError('Lab judge and mounted contact clock differ')
                force=self.pad_window.buf[-1]
        self.plant.update(self.t,self.heat,force,subpage)

class ButtonMic:
    """Mix a synthetic snap-action response into the generic contact microphone.
    Triggered by a mechanical displacement crossing (even on an empty stand).
    It cannot indicate dispensing success or the hidden reaction endpoint.
    """
    def __init__(self,base,plant):
        self.base=base; self.plant=plant
        self.current=0;self.latch=False
        self.clicks=deque(maxlen=4)
        t=np.arange(2304)/48000.
        self.frequencies=SND['snap_modes_hz']
        self.set_modes(*self.frequencies)
    def set_modes(self,f,g):
        t=np.arange(2304)/48000.
        self.impulse=np.exp(-t/.010)*(np.sin(2*np.pi*f*t)+.44*np.sin(2*np.pi*g*t))
    def push(self):
        self.current+=96
        self.base.push()
        x=self.plant.joints[2].qpos[0]
        if x<.003:self.latch=False
        if x>.008 and not self.latch:
            self.latch=True
            delay,gain=self.base.path(self.plant.d.body('meter_dock_1_plunger').xpos)
            self.clicks.append((self.current+delay,gain))
    def read(self):
        y=self.base.read().astype(float)
        for tick,gain in self.clicks:
            start=len(y)-(self.current-tick)
            i=max(-start,0);j=min(len(self.impulse),len(y)-start)
            if i<j:y[start+i:start+j]+=13700*gain*self.impulse[i:j]
        return np.rint(np.clip(y,-32768,32767)).astype('<i2')
