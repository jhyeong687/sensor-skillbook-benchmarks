"""Seven-channel M3L extension. The native environment exclusively owns the robot.
Auxiliary substeps run on a copy of its data. This copy must end in the identical integration state.
"""
import copy
import numpy as np
import mujoco as mj
from m3l_optics import Auxiliary,PLAN,SHOW
from kit.optics import Thermal
from kit.sense import NAMES,UNITS,Sound

LOCKED={'B':'opposite','wrist':'front'}
FLAG=mj.mjtState.mjSTATE_INTEGRATION
def state(m,d):
    x=np.empty(mj.mj_stateSize(m,FLAG));mj.mj_getState(m,d,x,FLAG);return x
class TopIR(Thermal):
    def __init__(self,m,d,seed):
        super().__init__(m,d,seed=seed,sub=3,pos=PLAN['thermal']['position'])
        # Do not tie any temperature to object id, geometry variant, release, reward, goal or seed.
        # Hand parts are assigned a single nominal temperature. The rest have one ambient temperature.
        self.set_surfaces({name:(26.,.85) for name in self.body_names if name not in ('world','object','walls','')})
    def trace(self):
        mj.mj_multiRay(self.m,self.d,self.pos,self.dirs,SHOW,True,-1,self.ids,self.dist,len(self.ids),3.5)
        return self.ids.copy()

class GroupSound(Sound):
    """Avoid treating each of 1024 collision boxes per finger as an independent sound source."""
    def __init__(self,m,d):
        self.by_geom=m.body_weldid[m.geom_bodyid]
        super().__init__(m,d,PLAN['microphone']['position'])
    def push(self):
        self.tick+=96
        current={};strongest={}
        for i,c in enumerate(self.d.contact):
            if c.efc_address<0:continue
            assert 0<=c.geom1<self.m.ngeom and 0<=c.geom2<self.m.ngeom
            ids=(self.by_geom[c.geom1],self.by_geom[c.geom2])
            mj.mj_contactForce(self.m,self.d,i,self.wrench)
            key=(min(ids),max(ids))
            v=max(0.,self.wrench[0])
            current[key]=current.get(key,0.)+v
            if v>strongest.get(key,(-1.,None))[0]:strongest[key]=(v,i)
        if self.prev is not None:
            for k,v in current.items():
                jump=v-self.prev.get(k,0.)
                if jump<.02:continue
                delay,gain=self.path(self.d.contact[strongest[k][1]].pos)
                self.history.append((self.tick+delay,gain*min(3.,np.log1p(jump)*.29)))
        while self.history and self.history[0][0]<self.tick-16000:self.history.popleft()
        self.prev=current

class Extra:
    def __init__(self,b,noise_seed=977,*,tap=None):
        self.tap=tap
        self.b=b;self.m=b.sim;self.d=copy.copy(b.mj_data)
        if abs(self.m.opt.timestep-.002)>1e-10 or b.skip_frame!=10:raise ValueError('Unexpected M3L clock')
        self.audio=GroupSound(self.m,b.mj_data)
        self.audio.d=self.d
        self.ir=TopIR(self.m,b.mj_data,noise_seed)
        self.pages=[0.,0.];self.heat=self.ir.capture();self.ir.d=self.d;self.tick=0;self.next=1
        self.vision=Auxiliary(b);self.check()
    def check(self):
        if not np.array_equal(state(self.m,self.b.mj_data),state(self.m,self.d)):
            raise RuntimeError('Substep observer diverged from the native simulator. Query rejected.')
    def advance(self):
        self.d.ctrl[:]=self.b.mj_data.ctrl
        for _ in range(11):
            mj.mj_step(self.m,self.d)
            self.tick+=1
            if self.tap is not None:self.tap(self.tick,self.d)
            self.audio.push()
            if self.tick*8>=self.next*500:
                parity=(self.next-1)%2
                image=self.ir.capture(parity)
                if parity==0:self.pending=self.tick/500.
                else:
                    self.heat=image
                    self.pages=[self.pending,self.tick/500.]
                self.next+=1
        self.check()
    def one(self,k):
        t=self.tick/500.;meta={}
        if k=='look_right':
            a=self.vision.read('B',LOCKED['B'])
            meta['source']='fixed supplementary RGB'
        elif k in ('look_wrist','measure_depth'):
            dep=k=='measure_depth';a=self.vision.read('wrist',LOCKED['wrist'],'depth' if dep else 'rgb')
            if dep:meta.update(range_mm=PLAN['readout']['range_mm'],zero_invalid=True)
            meta['source']='rigid base_mount camera'
        elif k=='sense_heat':
            a=self.heat.copy();t=self.pages[1]
            meta.update(pages_s=self.pages.copy(),source='visible surfaces, fixed temperature control')
        elif k=='listen':
            a=self.audio.read()
            meta.update(rate_hz=48000,valid_samples=min(12000,96*self.tick),first_s=max(0.,t-.25),source='synthesized welded body contact transients')
        else:raise KeyError(k)
        return dict(value=a,t_s=t,units=UNITS[NAMES.index(k)],**meta)
    def close(self):self.vision.close()
