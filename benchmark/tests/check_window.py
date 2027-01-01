"""Fixtures for the live pad projection, signed vectors and boundary clock.
These are algebra and message tests. They never run a collision solver.
"""
import sys
import unittest
import numpy as np
from pathlib import Path
from types import SimpleNamespace as Box

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from kit.pad_window import PadWindow, PhysicalPads, WIDTH, SHAPE
from kit.skillbook_touch import distribute, positions, EPS_M
from kit.contact_mount import MountedObserver


def rotation(x,y,z):
    a,b,c=np.cos([x,y,z]); d,e,f=np.sin([x,y,z])
    return np.array([[c,-f,0],[f,c,0],[0,0,1.]])@np.array([[b,0,e],[0.,1,0],[-e,0,b]])@np.array([[1,0,0],[0,a,-d],[0,d,a]])


def one(side,uv,force,kind):
    x=np.zeros(SHAPE)
    delta=np.linalg.norm(positions(kind)-uv,axis=1)
    near=sorted(range(77),key=lambda i:(delta[i],i))[:3]
    w=1./(delta[near]**2+EPS_M**2)
    for i,v in zip(near,w/w.sum()):x[side,i]=v*np.asarray(force)
    return x


class PadChecks(unittest.TestCase):
    def test_every_single_tick_and_next_window(self):
        for kind,width in WIDTH.items():
            for t in range(1,width+1):
                w=PadWindow(kind)
                a=np.zeros(SHAPE)
                w.append(0,a)
                self.assertEqual(w.packet(0)['value'].shape,(1,*SHAPE))
                for j in range(1,width+1):
                    a[0,0,2]=1e-9 if j==t else 0.
                    a[1,56,1]=-5001.25 if j==t else 0.
                    w.append(j,a)
                v=w.packet(width/500)
                self.assertEqual(v['value'][t-1,1,56,1],-5001.25)
                self.assertAlmostEqual(v['value'][t-1,0,0,2],1e-9,places=12)
                self.assertEqual(np.count_nonzero(v['value']),2)
                self.assertEqual(v['sample_times_s'],[i/500 for i in range(1,width+1)])
                v['value'][:]=80
                self.assertEqual(np.count_nonzero(w.packet(width/500)['value']),2)
                for j in range(width+1,width*2+1):w.append(j,np.zeros(SHAPE))
                self.assertFalse(w.packet(2*width/500)['value'].any())
                with self.assertRaises(RuntimeError):w.packet(width/500)
                with self.assertRaises(RuntimeError):w.packet(3*width/500)

    def test_reset_and_gap_rejection(self):
        w=PadWindow('insertion')
        x=np.ones(SHAPE)*8.25
        with self.assertRaises(RuntimeError):w.append(1,x)
        with self.assertRaises(RuntimeError):w.packet(0)
        w.append(0,x)
        np.testing.assert_array_equal(w.packet(0)['value'][0],x)
        for tick in (0,2,1.0,True):
            with self.assertRaises(RuntimeError):w.append(tick,x)
        with self.assertRaises(ValueError):w.append(1,x*np.nan)
        with self.assertRaises(ValueError):w.append(1,x[:1])
        w.append(1,x)
        with self.assertRaises(RuntimeError):w.packet(.002)

    def test_pad_point_both_sides_and_housing_exclusion(self):
        for kind in WIDTH:
            pad=PhysicalPads.__new__(PhysicalPads)
            pad.ids={4:0,7:1};pad.kind=kind;pad.m=None
            mids=[np.array([.108,-.003,.14]),np.array([.12,.05,.137])]
            axes=np.array([rotation(.21,.131,1.2),rotation(-.312,.662,.4)])
            if kind=='panda':
                pad.mounts=[(0,None,None),(1,None,None)]
                d=Box(site_xpos=mids,site_xmat=axes)
            else:
                rot=axes@rotation(np.pi/2,0,0)
                offset=np.array([0.,-.0026,.01875])
                pad.mounts=[(0,0,offset),(1,1,offset)]
                d=Box(xpos=mids-rot@offset,xmat=rot,site_xmat=axes)
            contacts=[]; expected=np.zeros(SHAPE);loads=[]
            for k,(side,sign) in enumerate([(0,1),(0,-1),(1,1),(1,-1)]):
                frame=rotation(.28*(k+1),-.517,.211)
                dist=-.0017
                uv=np.array([.00463-.002*k,.00098+.001*k])
                point=mids[side]+axes[side]@np.r_[uv,0.]
                normal=frame[0]
                midpoint=point-.5*sign*dist*normal
                ga,gb=(4 if not side else 7,9)
                if sign==1:ga,gb=gb,ga
                contacts.append(Box(geom1=ga,geom2=gb,efc_address=1,dist=dist,pos=midpoint,frame=frame))
                force=np.array([.75,-2.-k,.125+k])
                loads.append(frame@(axes[side]@force)*sign)
                expected+=one(side,uv,force,kind)
            # An inactive point, shell contact, and invalid geometry never enter a pad.
            for a,b,addr in ((4,8,-1),(8,9,2),(-1,7,2)):
                contacts.append(Box(geom1=a,geom2=b,efc_address=addr))
            def read(m,d,i,f):f[:3]=loads[i]
            d.contact=contacts;pad.force=read
            np.testing.assert_allclose(pad.read(d),expected,rtol=1e-6,atol=1e-7)
            d.contact=[]
            self.assertFalse(pad.read(d).any())
            d.contact=[Box(geom1=4,geom2=7,efc_address=0,dist=0.,pos=mids[0],frame=np.eye(3))]
            result=pad.read(d).sum(1,dtype=float)
            np.testing.assert_allclose(axes[0]@result[0]+axes[1]@result[1],0.,atol=1.e-6)

    def test_panda_passive_observer_clock(self):
        grid=Box(d=Box(time=10.))
        calls=[]
        def advance():grid.d.time+=.002
        stub=Box(sim=Box(step=advance))
        obj=MountedObserver(stub,grid,lambda i,g,z:calls.append(i))
        for _ in range(50):stub.sim.step()
        self.assertEqual(calls,list(range(51)))
        grid.d.time+=.002
        with self.assertRaises(RuntimeError):stub.sim.step()
        obj.close()
        self.assertIs(stub.sim.step,advance)


if __name__=='__main__':unittest.main(verbosity=2)
