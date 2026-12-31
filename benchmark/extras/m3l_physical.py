"""Compare native angular touch bins to individual collision boxes in the two physical M3L pad grids.
Native and physical readings are separate. No inpainting, interpolation, geometry edits or success input.
"""
from pathlib import Path
import numpy as np,sys,json,hashlib,math,argparse
from m3l_acquire import BASE,create,reset,close,rgb
sys.path.insert(0,str(BASE))
import mujoco as mj
from kit.visual_geometry import Export,camera,configured
from kit.tactile import from_m3l
from m3l_optics import PLAN,Auxiliary
from m3l_sensors import LOCKED,state
class Taxels:
    def __init__(self,m):
        self.sides=['left','right'];self.pad=[];self.ix={};self.m=m
        for side,name in enumerate(self.sides):
            b=m.body(name+'_pad').id;self.pad.append(b)
            ix=np.flatnonzero((m.geom_bodyid==b)&(m.geom_group==3))
            assert len(ix)==1024
            p=m.geom_pos[ix];vx=np.unique(np.round(p[:,0],9));vz=np.unique(np.round(p[:,2],9))
            assert len(vx)==len(vz)==32 and len(np.unique(p[:,1]))==1
            assert np.allclose(np.diff(vx),.022/32,rtol=1e-6) and np.allclose(np.diff(vz),.0375/32,rtol=1e-6)
            for j,g in enumerate(ix):
                col=int(np.argmin(abs(vx-p[j,0])));row=int(np.argmin(abs(vz-p[j,2])))
                self.ix[int(g)]=(side,row,col)
        assert len(self.ix)==2048
    def read(self,d,diag=False):
        m=self.m;v=np.zeros((2,32,32,3));tmp=np.empty(6);maxout=0.;rows=[];hits=0
        sites=[d.site('touch_'+k) for k in self.sides]
        rot=[s.xmat.reshape(3,3) for s in sites]
        local=[d.xmat[i].reshape(3,3) for i in self.pad]
        for i,c in enumerate(d.contact):
            if c.efc_address<0:continue
            for a,b,s in ((c.geom1,c.geom2,-1),(c.geom2,c.geom1,1)):
                if a not in self.ix:continue
                k,r,u=self.ix[a]
                mj.mj_contactForce(m,d,i,tmp)
                f=(tmp[:3]*s)@c.frame.reshape(3,3)@rot[k]
                v[k,r,u]+=f
                if diag and abs(f).max()>1e-6:
                    hits+=1
                    pt=c.pos+.5*s*c.dist*c.frame[:3]
                    ex=max(0.,(abs((pt-d.geom_xpos[a])@local[k])-m.geom_size[a]).max())
                    maxout=max(maxout,float(ex))
                    p=(c.pos-sites[k].xpos)@rot[k]
                    col=int(math.ceil((math.degrees(math.atan2(p[0],-p[2]))+14)/28*32)-1)
                    row=int(math.ceil((math.degrees(math.atan2(p[1],math.hypot(p[0],p[2])))+23)/46*32)-1)
                    other_body=m.geom_bodyid[b]
                    point=(c.pos-.5*s*c.dist*c.frame[:3]-d.xpos[other_body])@d.xmat[other_body].reshape(3,3)
                    rows.append([k,u,r,col,row,int(other_body),*f,*point,*pt,ex])
        return v,rows,maxout
def verify(a,seed):
    e=create();obs=reset(e,seed);b=e.unwrapped;m,d=b.sim,b.mj_data
    sensor=Taxels(m);ref=np.load(a.src/'grid'/f'm3l_touch_{seed}.npz')
    logged=np.load(a.src/'m3l_rig'/f'full_{seed}.npz');aux=Auxiliary(b)
    pt,at,up,deg,cam=aux.mount('B',LOCKED['B'])
    setup=dict(A=camera(m,d,0),B=configured(dict(xyz=pt.tolist(),aim=at.tolist(),up=up.tolist(),vfov=deg)),
               ir=dict(xyz=PLAN['thermal']['position'],forward=[0.,0.,-1.],up=[-1.,0.,0.],vfov=35),
               mic=dict(xyz=PLAN['microphone']['position']))
    exp=Export(m,d,a.geometry,str(seed),2,.022,70,setup)
    trace=[];mapped=[];peak=0.;err=0.;total=0.;partners=set();flags=[]
    try:
        for j in range(len(ref['time'])):
            if j:obs,_,_,_,_=e.step(ref['actions'][j-1])
            assert np.array_equal(obs['tactile'],ref['native'][j])
            assert hashlib.sha256(state(m,d).tobytes()).hexdigest()==logged['states'][j]
            v,h,ext=sensor.read(d,True);x=from_m3l(obs['tactile']);rep=np.zeros_like(x)
            for q in h:
                k,u,r,col,row,other=q[:6];partners.add(m.body(other).name)
                if 0<=col<32 and 0<=row<32:rep[k,row,col]+=q[6:9]
                trace.append((j,*q))
            peak=max(peak,ext);err=max(err,float(np.max(abs(rep-x))))
            total=max(total,float(abs(v.sum((1,2))-x.sum((1,2))).max()))
            mapped.append(v)
            p,t,u,deg,_=aux.mount('wrist',LOCKED['wrist'])
            wrist=configured(dict(xyz=p.tolist(),aim=t.tolist(),up=u.tolist(),vfov=deg))
            pads=[(d.xpos[q]+d.xmat[q].reshape(3,3)@np.array([0.,-.0066,.01875])).tolist() for q in sensor.pad]
            exp.push(dict(wrist=wrist,pads=pads))
            flags.append([int(np.count_nonzero(z[...,2]>1e-6)) for z in v])
        exp.finish()
        rows=np.array(trace);data=np.array(mapped)
        assert err<1e-4 and total<1e-4,(err,total)
        assert partners=={'object'},partners
        def report(y):
            rr,cc=np.where(y>1e-6)
            return [int(len(np.unique(cc))),int(len(np.unique(rr))),int(len(rr))]
        info=dict(seed=seed,verified_frames=len(mapped),loaded_contacts=len(trace),partners=sorted(partners),max_sensor_error_N=err,
            max_resultant_delta_N=total,max_contact_offset_from_box_mm=peak*1e3,excess_above_0p1mm=int((rows[:,-1]>1e-4).sum()),
            native_end=[report(z[...,2]) for z in ref['signed'][-1]],tiles_end=[report(z[...,2]) for z in data[-1]],
            pad_dimensions_mm=[22.,37.5],tile_pitch_mm=[.6875,1.171875],tile_plane_axes=['pad local x','pad local z'])
        a.out.mkdir(exist_ok=True,parents=True)
        np.savez_compressed(a.out/f'mapped_{seed}.npz',taxels=data.astype('<f4'),contacts=rows,
            fields='i side padU padV nativeU nativeV partner Fu Fv Fn localU localV localW X Y Z excess_m'.split())
        (a.out/f'mapped_{seed}.json').write_text(json.dumps(info,indent=1)+'\n')
        print(info,flush=True)
    finally:aux.close();close(e)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--src',default=Path('reference'),type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--geometry',type=Path,required=True)
    args=p.parse_args()
    for i in [20100,20101,20102]:verify(args,i)

