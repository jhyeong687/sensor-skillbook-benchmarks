"""Inert array fixtures for the host log and lab judge. Never opens a scene."""
from pathlib import Path
from types import SimpleNamespace as Bag
import sys
import tempfile
import unittest

import numpy as np

K=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(K))
from kit.contact_diagnostics import ContactLog, COLUMNS
from kit.compliant_hand import PAD,SHELL
from kit.pad_window import PadWindow
from kit.lab.plant import LabRig


def fixture(k=1,dim=4):
    names=PAD+SHELL+('obj','extra')
    model=Bag(ngeom=len(names),geom_bodyid=np.arange(len(names)),opt=Bag(timestep=.002))
    model.geom=lambda n: Bag(id=names.index(n)) if isinstance(n,str) else Bag(name=names[n])
    model.body=lambda n: Bag(name=names[n])
    model.site=lambda n: Bag(id=int(n.endswith('right')))
    model.actuator=lambda n: Bag(id=int(n[-1])-1)
    # Decode a fictitious directly specified row in the native output units.
    h=.002
    cx=2*np.sqrt(2.e4*.01)+h*2.e4
    dn=h*cx/k
    kbip=np.zeros((dim,4))
    kbip[0,:3]=(2.e4/(cx*h*.5),1/h,.5)
    kbip[1:,1]=1/(h*np.sqrt(20.))
    inverse=np.r_[dn,dn*20,dn*20,dn*20*.005**2][:dim]
    con=Bag(geom1=0,geom2=1 if k==2 else 4,dim=dim,efc_address=0,frame=np.eye(3).ravel(),
            pos=np.arange(3),dist=-.0001,includemargin=0.,friction=[1,1,.005,0,0])
    data=Bag(contact=[Bag(efc_address=-1),Bag(efc_address=0,geom1=4,geom2=5),con],
             site_xpos=np.zeros((2,3)),site_xmat=np.tile(np.eye(3).ravel(), (2,1)),
             nefc=dim,efc_D=inverse,efc_R=1/inverse,efc_KBIP=kbip,
             efc_state=np.array([3]*dim,dtype=np.int32),efc_vel=np.arange(dim)*.01,
             efc_force=np.array([2100.,-3.,4.,.5])[:dim],efc_aref=np.zeros(dim),
             qacc=np.arange(dim,dtype=float),actuator_force=np.array([20.,-20.]))
    return model,data


def multiply(m,d,out,value):
    out[:]=value


class HostCheck(unittest.TestCase):
    def test_all_sizes_preserved(self):
        for label,layers,dim in [('stock',1,3),('fitted',1,3),('compliant',1,4),('compliant',2,4)]:
            m,d=fixture(layers,dim)
            log=ContactLog(m,label,True,multiply=multiply)
            log.tap(0,d)
            d.efc_force[0]=1.e-10
            log.tap(1,d)
            d.contact=[]
            log.tap(2,d)
            with tempfile.TemporaryDirectory() as folder:
                log.save(folder)
                with np.load(Path(folder)/'contact-solver.npz',allow_pickle=False) as z:
                    np.testing.assert_array_equal(z['offsets'],[0,1,2,2])
                    self.assertEqual(len(z['columns']),len(COLUMNS))
                    self.assertEqual(z['rows'].shape,(2,len(COLUMNS)))
                    v=z['rows']
                    np.testing.assert_array_equal(v[:,COLUMNS.index('normal_N')],[2100.,1.e-10])
                    self.assertEqual(v[0,COLUMNS.index('Jt2_qacc')],2.)
                    self.assertEqual(v[0,COLUMNS.index('torsion_Nm')],.5 if dim==4 else 0.)
                    self.assertEqual(v[0,COLUMNS.index('right_drive_N')],-20.)
            with self.assertRaises(RuntimeError):
                log.tap(4,d)

    def test_independent_host_report(self):
        from kit.contact_report import report
        from kit.skillbook_touch import distribute
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)
            m,d=fixture()
            log=ContactLog(m,'compliant',True,multiply=multiply)
            pads=PadWindow(archive=True)
            con=d.contact[-1]
            con.pos[:]=0
            d.qacc[:]=d.efc_vel[:]=d.efc_aref[:]=0.
            d.efc_force[:]=0.
            d.efc_aref[0]=2/d.efc_D[0]
            # Isolated algebra fixtures, no MuJoCo state or time integration.
            for i in (0,1,2,3):
                d.efc_state[:]=(0,1,4,0)[i]
                if i==0:
                    d.qacc[0]=d.efc_aref[0]+100
                if i==1:
                    d.qacc[0]=0.
                    d.efc_force[0]=2.
                if i==2:
                    d.qacc[:]=[0.,3.,4.,0.]
                    d.efc_force[0]=(2.+5*d.efc_D[0])/1.05
                    d.efc_force[1:3]=-d.efc_force[0]*np.array([.6,.8])
                if i==3:
                    d.contact=[]
                log.tap(i,d)
                # Normal = world X. This pad is geom1 so force and point use -1.
                z=distribute([0],[[.00005,0]],[-d.efc_force[:3]]) if i!=3 else np.zeros((2,77,3))
                pads.append(i,z)
            log.save(folder)
            pads.save(folder)
            digest=report(folder,folder/'rows.csv')
            self.assertEqual(digest['peak_tick'],2)
            self.assertEqual(digest['samples'],4)
            self.assertEqual(digest['constraints'],3)
            self.assertLess(digest['max_projection_error_N'],1.e-6)
            self.assertLess(digest['max_normal_residual_N'],1.e-10)
            self.assertEqual(len((folder/'rows.csv').read_text().splitlines()),4)
            with self.assertRaises(FileExistsError):
                report(folder,folder/'rows.csv')
            # Corrupt a saved point to ensure it cannot silently drift.
            with np.load(folder/'contact-raw.npz',allow_pickle=False) as z:
                fields=dict(z)
            fields['force_N'][2,0,0,0]+=.1
            np.savez(folder/'contact-raw.npz',**fields)
            with self.assertRaises(AssertionError):
                report(folder)

    def test_empty_contact_report(self):
        from kit.contact_report import report
        m,d=fixture()
        d.contact=[]
        log=ContactLog(m,'compliant',True,multiply=multiply)
        pads=PadWindow(archive=True)
        with tempfile.TemporaryDirectory() as folder:
            log.tap(0,d)
            pads.append(0,np.zeros((2,77,3)))
            log.save(folder)
            pads.save(folder)
            status=report(folder)
            self.assertEqual(status['max_normal_residual_N'],0)
            self.assertEqual(status['peak_pad_N'],0)
            self.assertEqual(status['constraints'],0)


    def test_incorrect_law(self):
        for k in (1,2):
            m,d=fixture(k)
            log=ContactLog(m,'compliant',False,multiply=multiply)
            d.efc_D[0]*=2
            with self.assertRaises(RuntimeError): log.tap(0,d)
            d.efc_D[0]/=2
            d.contact[-1].includemargin=.001
            with self.assertRaises(RuntimeError): log.tap(0,d)
            d.contact[-1].includemargin=0
            d.contact[-1].dist=.00001
            with self.assertRaises(RuntimeError): log.tap(0,d)
            self.assertIsNone(log.buffer)

    def test_lab_judge_uses_native_clock(self):
        # No environment or plant construction. Feed numerical fixtures only.
        history=[]
        sensor=PadWindow()
        judge=Bag(update=lambda t,heat,force,subpage: history.append(force))
        stub=Bag(pad_window=sensor,plant=judge,heat=None)
        for j in range(26):
            x=np.zeros((2,77,3))
            x[0,1,2]=j
            sensor.append(j,x)
            if j:
                stub.tick=j
                stub.t=j/500.
                LabRig._instrument(stub,False)
        self.assertEqual([x[0,1,2] for x in history if x is not None],[5,10,15,20,25])
        self.assertEqual(len(sensor.buf),25)
        self.assertEqual(sensor.packet(.05)['value'][0,0,1,2],1)
        stub.tick=30
        with self.assertRaises(RuntimeError):
            LabRig._instrument(stub,False)


if __name__=='__main__':
    unittest.main(verbosity=2)
