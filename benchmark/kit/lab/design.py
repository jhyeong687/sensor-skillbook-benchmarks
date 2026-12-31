"""Original reusable bench assets. Dimensions in mm, compiled MJCF in metres.
The silhouette, graduation ticks, liquid, hoses and fittings are actual 3D geometry.
No goal colours or privileged labels. Rebuild with python -m kit.lab.design.
"""
from __future__ import annotations
from pathlib import Path
import xml.etree.ElementTree as X
import numpy as np
from math import sin,cos,pi
from . import HERE
from ..bench import LOCAL,ROOT
D=HERE/'geo'
COL={
 'ivory':'e3e8e7','fog':'b1c2c9','pale':'8095a0','ink':'1d2e39','rubber':'14202a',
 'graphite':'364a57','sea':'007b7c','petrol':'06545d','cyan':'1acece','band':'067995',
 'gold':'fbb04f','orange':'ee662d','rust':'b84317','mint':'50eac1','black':'121f28',
 'white':'fafcfa','steel':'91a0a9','silver':'c1d0d5','tungsten':'415668','blue':'315c9b',
 'amber':'823609','honey':'b86417','deep':'391605','glass':'bbecf3','water':'91dce6',
 'edge':'daffff','top':'7bced4','burette':'6dc9c4','greenglass':'207b7f',
 'oil':'d0a659','wall':'c8d4d6','bench':'394e5a','dots':'798a95','shelf':'e0e7e5'}
ALPHA={'amber':.84, 'glass':.25,'water':.57,'edge':.7,'top':.73,'burette':.43,'greenglass':.68}
def xyz(v):return ' '.join(format(float(i),'.8g') for i in v)
def mm(v):return xyz(np.array(v)/1000.)
def rgba(k):
    h=COL[k]
    return xyz([int(h[j:j+2],16)/255. for j in (0,2,4)]+[ALPHA.get(k,1.)])
class Scene:
    """Rotational solids, swept tubing and rounded housings, merged per material."""
    def __init__(self,asset,parent,label):
        self.asset=asset;self.parent=parent;self.label=label
        self.parts={}
    def mesh(self,k,verts,faces):
        v,f=self.parts.setdefault(k,([],[]))
        n=len(v)
        v.extend(verts)
        f.extend((a+n,b+n,c+n) for a,b,c in faces)
    def sweep(self,k,rings,wrap=True,cap=True,reverse=False):
        v=np.array(rings,dtype=float)
        m,n,_=v.shape;f=[]
        for j in range(m-1):
            for i in range(n-int(not wrap)):
                a=j*n+i;b=j*n+(i+1)%n
                f.extend([(a,b,b+n),(a,b+n,a+n)])
        if cap:
            z=(m-1)*n
            for i in range(1,n-1):
                f.extend([(0,i+1,i),(z,z+i,z+i+1)])
        if reverse:f=[(a,c,b) for a,b,c in f]
        self.mesh(k,v.reshape(-1,3),f)
    def turn(self,k,x,y,profile,n=48,theta=0,arc=2*pi,cap=True):
        wrap=abs(arc-2*pi)<1e-6
        a=np.linspace(theta,theta+arc,n,endpoint=not wrap)
        self.sweep(k,[np.c_[x+rad*np.cos(a),y+rad*np.sin(a),np.full(n,z)] for rad,z in profile],wrap,cap)
    def cyl(self,k,x,y,z,r,h,n=36,bevel=0):
        p=[(r,z-h/2),(r,z+h/2)] if not bevel else [(r-bevel,z-h/2),(r,z-h/2+bevel),(r,z+h/2-bevel),(r-bevel,z+h/2)]
        self.turn(k,x,y,p,n)
    def ring(self,k,x,y,z,r,thick,height,n=48):
        a,b=z-height/2,z+height/2
        self.turn(k,x,y,[(r,a),(r,b),(r-thick,b),(r-thick,a),(r,a)],n,cap=False)
    def box(self,k,x,y,z,w,d,h,r=0,bev=0,rot=0):
        def border(amt,zz):
            X=w*.5-amt;Y=d*.5-amt
            off=max(0,min(r-amt,X,Y))
            pts=[]
            for j,(a,b) in enumerate(((X-off,Y-off),(-X+off,Y-off),(-X+off,-Y+off),(X-off,-Y+off))):
                for ph in (np.linspace(j*pi/2,(j+1)*pi/2,6) if r>0 else [0]):
                    u=a+off*cos(ph);v=b+off*sin(ph)
                    pts.append((x+cos(rot)*u-sin(rot)*v,y+sin(rot)*u+cos(rot)*v,zz))
            return pts
        a,b=z-h*.5,z+h*.5
        rings=[border(0,a),border(0,b)] if not bev else [border(bev,a),border(0,a+bev),border(0,b-bev),border(bev,b)]
        self.sweep(k,rings)
    def tube(self,k,pts,r=1.2,n=9):
        v=np.asarray(pts,dtype=float)
        rings=[];u=np.array([1.,0.,0.])
        for i,p in enumerate(v):
            w=v[min(i+1,len(v)-1)]-v[max(i-1,0)]
            w=w/np.linalg.norm(w)
            if abs(w@u)>.99:u=np.array([0.,1.,0.]) if abs(w[1])<.9 else np.array([0.,0.,1.])
            u=u-w*(u@w);u/=np.linalg.norm(u)
            t=np.cross(w,u)
            ph=np.arange(n)*2*pi/n
            rings.append(p+r*(np.outer(np.cos(ph),u)+np.outer(np.sin(ph),t)))
        self.sweep(k,rings)
    def curve(self,k,P,r=1.5,n=8):
        from scipy.interpolate import CubicSpline
        v=np.array(P,dtype=float);t=np.r_[0,np.linalg.norm(np.diff(v,axis=0),axis=1).cumsum()]
        self.tube(k,CubicSpline(t,v,bc_type='natural')(np.linspace(0,t[-1],44)),r,n)
    def ribs(self,k,x,y,r,z,h,count=32):
        for j in range(count):
            a=j*2*pi/count
            self.box(k,x+r*cos(a),y+r*sin(a),z,1.1,1.6,h,rot=a)
    def ticks(self,k,x,y,r,z,dz,count=13,theta=-1.05):
        for i in range(count):
            w=min(13,r*.8) if i%5==0 else min(7,r*.38)
            self.turn(k,x,y,[(r,z+dz*i),(r,z+dz*i+.8)],6,theta-w/r,w/r,False)
    def save(self):
        D.mkdir(exist_ok=True)
        for k,(v,f) in self.parts.items():
            name=self.label+'_'+k
            obj=D/(name+'.obj')
            # In OBJ coordinates retain millimetres and convert in MJCF.
            with obj.open('w') as fp:
                for p in v:fp.write('v '+' '.join(f'{q:.5f}' for q in p)+'\n')
                for a,b,c in f:fp.write(f'f {a+1} {b+1} {c+1}\n')
            X.SubElement(self.asset,'mesh',name=name,file='geo/'+obj.name,scale='.001 .001 .001',smoothnormal='false')
            shin=k in ('steel','silver','amber','glass','edge','top','water','tungsten','greenglass')
            X.SubElement(self.asset,'material',name=name,rgba=rgba(k),specular='.78' if shin else '.15',shininess='.68' if shin else '.23')
            X.SubElement(self.parent,'geom',name=name,type='mesh',mesh=name,material=name,mass='0',group='1',contype='0',conaffinity='0')
def cleanroot(file):
    root=X.parse(HERE/file).getroot()
    asset=root.find('asset')
    asset.clear()
    ob=root.find('worldbody/body/body')
    for p in list(ob.iter('body')):
        for child in list(p.findall('geom')):
            if child.get('group')=='1':p.remove(child)
    return root,asset,ob
def output(root,path):
    X.indent(root,space='  ')
    X.ElementTree(root).write(path,encoding='unicode')
def build_cell():
    root,assets,obj=cleanroot('sample_cell.xml')
    s=Scene(assets,obj,'cell')
    # Open, straight-sided reaction cell with a low-index meniscus and identically
    # marked insulated collars. Visible geometry never depends on temperature.
    s.turn('glass',0,0,[(20,-42),(23,-41.8),(24.9,-39),(24.9,39),(23.4,39),(23.4,-37),(22,-39)],64)
    s.ring('edge',0,0,-39.7,24.9,2.25,2.3)
    s.cyl('water',0,0,-9,23,59,n=52)
    s.turn('top',0,0,[(23,20.55),(23.25,21.6),(22.6,21.3),(21,20.75),(.3,20.7)],56)
    s.ring('edge',0,0,21.2,23.3,.65,.65)
    s.cyl('white',0,0,-35.3,2.6,4,20)
    s.tube('white',[(-8,0,-35.5),(8,0,-35.5)],2.45,14)
    s.ring('petrol',0,0,-33.8,25,1.9,6.)
    s.ring('cyan',0,0,-30.5,25.05,1.4,.8)
    s.ring('band',0,0,33,25.04,2.,7)
    s.ring('cyan',0,0,38.9,25.4,6.7,6.3)
    s.ring('edge',0,0,42,24.7,1.7,.6)
    for a in [-1.05,pi-1.05,0.,pi]:
        s.ticks('white',0,0,25.06,-25,3.15,16,theta=a)
        for i in (0,5,10,15):
            s.turn('white',0,0,[(25.08,-25+3.15*i),(25.08,-23+3.15*i)],4,a+.05,.085,False)
    for a in (-2.45,.69):
        s.turn('ivory',0,0,[(25.08,5),(25.08,22)],14,a,.71,False)
        for dz in (7,10.3,13,16):
            s.turn('graphite',0,0,[(25.16,dz),(25.16,dz+1.15)],10,a+.12,.32 if dz==16 else .46,False)
    s.save()
    output(root,HERE/'sample_cell.xml')

def reagent(s,x,y,z):
    """Bottle-top burette, graduated piston chamber and a return line."""
    s.box('rubber',x,y,z+2,111,112,4,12,1)
    s.box('ivory',x,y,z+12,115,116,18,12,2)
    s.box('petrol',x,y,z+22,115,116,4,12,1)
    s.box('graphite',x,y,z+24.5,106,107,2,8)
    s.box('petrol',x,y-58.2,z+12,57,1,12,0)
    for i in range(4):s.box('mint' if i==0 else 'fog',x+20-i*5,y-58.8,z+12,2,.3,2)
    a=z+25.5
    s.turn('amber',x,y,[(34,a),(39,a+1),(42,a+5),(42,a+100),(41,a+106),(38,a+111),(30,a+117),
                          (23,a+123),(21,a+129),(21,a+140)],64)
    s.cyl('deep',x,y,a+3,40,4,56,1)
    s.cyl('honey',x,y,a+43,40.5,78,56,2)
    s.ring('deep',x,y,a+82,41.3,2,1.5)
    s.cyl('tungsten',x,y,a+139,26,17,52,1.5)
    s.ribs('ink',x,y,26,a+139,13,36)
    s.cyl('silver',x,y,a+149,21,3)
    s.cyl('burette',x,y,a+182,21,64,56)
    s.ring('greenglass',x,y,a+154,21.3,2,4)
    s.cyl('ivory',x,y,a+194,4.5,54)
    s.cyl('fog',x,y,a+167,15,12,42,1.8)
    s.cyl('ink',x,y,a+162,15.4,3)
    s.ticks('ink',x,y,21.4,a+157,2.6,21,theta=-1.1)
    s.cyl('petrol',x,y,a+219,25,16,56,1.7)
    s.cyl('ivory',x,y,a+256,25,60,56,2.5)
    s.cyl('fog',x,y,a+286,21,1,44)
    s.cyl('sea',x,y,a+286.8,16,1,44)
    s.tube('petrol',[(x,y-24,a+245),(x,y-24,a+275)],5)
    s.tube('mint',[(x,y-29,a+260),(x,y-29,a+269)],1.)
    s.tube('petrol',[(x-22,y,a+219),(x-32,y,a+219)],6)
    s.tube('white',[(x-32,y,a+219),(x-40,y,a+219)],4)
    s.tube('white',[(x+16,y,a+219),(x+33,y,a+219)],5)
    s.curve('burette',[(x+32,y,a+219),(x+49,y,a+209),(x+52,y,a+160),(x+27,y,a+146)],2.)
    return x-40,y,a+219

def glassware(s):
    # Tube rack behind the sample area. It is not an interactive fixture.
    x,y,z=62,357,40
    for side in (-1,1):s.box('ivory',x+side*91,y,z+36,6,52,72,2,.7)
    for dz in (4,31,69):
        s.box('pale' if dz==4 else 'ivory',x,y,z+dz,185,52,6,3,1)
    for i in range(7):
        for j in range(2):
            xx=x-75+25*i;yy=y-11+22*j
            s.turn('glass',xx,yy,[(1,z+8),(5,z+10),(7,z+13),(7.6,z+17),(7.6,z+107),(6.7,z+107),(6.7,z+17),(5,z+12)],20)
            s.ring('edge',xx,yy,z+107,8.1,1.6,2,20)
            s.ring('pale',xx,yy,z+72,9,1.8,1,20)
            if (j+i)%3==1:s.cyl('water',xx,yy,z+31,6.6,36,18,2)
            if j==1 and i in (0,5,6):
                s.cyl('blue',xx,yy,z+111,8.7,9,20,.8)
    # Long graduated cylinder with a hexagonal foot, beaded mouth and liquid meniscus.
    x,y=207,330
    s.cyl('pale',x,y,z+3,31,6,6)
    s.cyl('glass',x,y,z+99,14,187,42)
    s.ring('edge',x,y,z+192,15,2,3)
    s.ring('edge',x,y,z+10,16,3,6)
    s.cyl('water',x,y,z+41,12.8,63,42)
    s.ticks('white',x,y,14.15,z+16,4,41)
    s.ticks('white',x,y,14.15,z+16,4,41,theta=-.2)
    for x,y,k in ((300,297,1.),(277,154,.73)):
        t=lambda pts:[(a*k,z+b*k) for a,b in pts]
        s.turn('glass',x,y,t([(31,0),(38,1),(42,5),(43,10),(41,19),(16,97),(15,105),(15,139),(16.9,142),(15,144),(13.5,143),(13.5,98),(41,9),(37,4)]),56)
        s.ring('edge',x,y,z+142*k,17*k,3*k,3*k)
        s.ring('edge',x,y,z+5*k,42*k,2*k,2.6*k)
        s.turn('water',x,y,t([(35,4),(40,8),(40.5,13),(31,43)]),54)
        s.ring('edge',x,y,z+43*k,31.6*k,1.2*k,1.2*k)
        for i in range(6):
            t0=20+i*10
            s.turn('white',x,y,t([(41.3-(t0-19)*.32,t0),(41.3-(t0-19)*.32,t0+1.3)]),8,-1.75,.65 if i%2 else .4,False)

def build_station():
    root,a,b=cleanroot('meter_dock.xml')
    for child in b.findall('body'):
        if child.get('name')=='carriage':b.remove(child)
    s=Scene(a,b,'station')
    s.box('rubber',0,-80,41.3,139,289,3.7,15,1)
    s.box('ivory',0,-80,46.2,144,296,7.6,14,1.8)
    s.box('graphite',0,-158,55,126,129,9.9,13,2)
    s.box('ivory',0,-158,65,124,127,14.3,12,2.7)
    s.box('pale',0,-158,71,117,118,3.1,10,.9)
    s.box('graphite',0,-158,72.4,115,116,2.8,9,.6)
    s.box('black',0,-114,74,83,21,1.4,3)
    for i in range(12):
        s.box('mint' if i<4 else 'tungsten',-31+i*4,-114,74.8,2.5,10,1)
    for i in range(3):s.cyl('fog',25+5*i,-114,75.,1.4,.7,12)
    for x in (-49,49):
        for y in (-109,-207):
            s.cyl('silver',x,y,74,2.1,.9,12)
            s.box('ink',x,y,74.5,.7,3,.2,rot=.7)
    s.cyl('rubber',0,-158,74.3,40,1.6,56)
    s.cyl('silver',0,-158,74.7,39,2.1,56)
    s.cyl('black',0,-158,75.8,36,1.,56)
    s.cyl('steel',0,0,51,58,2.5,64)
    s.cyl('rubber',0,0,52,56,2,64)
    s.cyl('white',0,0,54,55,6,64,1.4)
    s.ring('fog',0,0,57.05,49,1.,.3,64)
    s.ring('sea',0,0,57.1,28,1,.3,56)
    for xx,yy in [(0,-48),(0,48),(-48,0),(48,0)]:
        s.cyl('petrol',xx,yy,57.34,1.5,.26,16)
    # Right support foot and a vertical stainless post.
    s.box('ivory',112,0,44.6,115,70,10,9,2)
    s.cyl('tungsten',145,0,53,20,9,42,1)
    s.cyl('silver',145,0,60,16,8)
    s.cyl('steel',145,0,198,8,270,40,1)
    s.cyl('silver',145,0,335,8.5,6)
    s.cyl('ink',145,0,236,14,40,36,2)
    s.box('graphite',132,0,236,40,27,35,5,1)
    s.box('tungsten',132,0,218,33,24,20,3,1)
    s.cyl('ivory',145,-1,258,4.5,16,30)
    s.cyl('petrol',145,-1,266,4.,4,20)
    s.tube('silver',[(145,-13,231),(145,-29,231)],4.5,20)
    s.tube('ink',[(145,-25,231),(145,-37,231)],12,32)
    s.tube('steel',[(145,-37,231),(145,-38,231)],6,22)
    for i in range(18):
        u,v=11.7*cos(i*pi/9),11.7*sin(i*pi/9)
        s.tube('tungsten',[(145+u,-25,231+v),(145+u,-36,231+v)],.8,6)
    # Position chosen to avoid blocking either gripper trajectory.
    source=reagent(s,232,-122,40)
    s.curve('burette',[source,(170,-121,292),(146,-77,309),(145,-18,301),(145,-1,267)],2.3)
    s.curve('ink',[(145,0,320),(161,32,328),(190,65,210),(187,70,75),(224,64,48),(268,22,47),(274,-67,52)],2)
    # Short sample tray and tray markings. Centre surface remains the original tabletop.
    s.box('graphite',-21,180,40.18,312,142,.34,10)
    for yy in [109,251]:s.box('fog',-21,yy,42.4,315,3.2,5.,1,.5)
    for xx in [-177,135]:s.box('fog',xx,180,42.4,3.2,143,5.,1,.5)
    for xx in [-103,68]:
        s.ring('pale',xx,180,40.52,51,1,.15)
        for i in range(5):s.box('fog',xx-5+2*i,116,40.5,.6,4,.2)
    glassware(s)
    s.save()
    s=Scene(a,b.find('body[@name="plunger"]'),'key')
    s.cyl('rust',0,0,-1,34,14,56,1)
    s.cyl('orange',0,0,3,34,10,56,2.6)
    s.ring('gold',0,0,8,28,.9,.4)
    s.box('ivory',0,0,8.1,2.8,15,.35,1)
    s.box('ivory',0,0,8.1,15,2.8,.38,1)
    s.save()
    # The two internal coordinates are driven by the instrument, not the robot.
    head=X.SubElement(b,'body',name='carriage',gravcomp='1',pos='.098 0 0')
    X.SubElement(head,'joint',name='reach',type='slide',axis='-1 0 0',range='0 .101',limited='true',damping='2',armature='.007')
    X.SubElement(head,'inertial',mass='.04',pos='.065 0 .218',diaginertia='.0002 .0002 .0002')
    s=Scene(a,head,'guide')
    s.box('steel',88,0,218,139,10,10,2)
    s.box('tungsten',35,0,218,20,27,17,4,1)
    s.cyl('fog',36,0,231,7,16,28)
    s.cyl('petrol',36,0,244,4.7,10,28)
    s.cyl('steel',36,0,204,6.7,13,28)
    s.save()
    head=X.SubElement(head,'body',name='pipette',gravcomp='1')
    X.SubElement(head,'joint',name='dip',type='slide',axis='0 0 -1',range='0 .064',limited='true',damping='2',armature='.007')
    X.SubElement(head,'inertial',mass='.06',pos='0 0 .22',diaginertia='.0003 .0003 .0003')
    s=Scene(a,head,'head')
    s.cyl('silver',36,0,259,4,98,24)
    s.box('tungsten',28,0,207,28,18,13,3,1)
    s.cyl('ink',16,0,215,17,24,38,1)
    s.cyl('petrol',13,7,232,7,25,36,1)
    s.cyl('fog',13,7,252,5,17)
    s.cyl('ivory',13,7,184,6,45,32,1)
    s.cyl('silver',13,7,156,2.4,17)
    s.cyl('steel',13,7,154,1.4,13)
    s.cyl('white',11,-9,196,3.5,61)
    s.cyl('fog',11,-9,200,5,17)
    s.cyl('silver',11,-9,163,1.3,19)
    s.cyl('gold',11,-9,153.5,1.4,1,20)
    s.curve('ink',[(13,7,260),(15,9,278),(24,9,298),(31,8,308),(36,0,306)],1.75)
    s.curve('burette',[(11,-9,225),(12,-9,245),(21,-8,266),(33,-6,273),(36,0,276)],2.)
    s.save()
    for g in list(b.findall('geom')):
        if g.get('name') in ('stand_barrier','bottle_barrier','rail_base'):b.remove(g)
    for name,pos,size in [('stand_barrier',[145,0,188],[9,148]),('bottle_barrier',[232,-122,143],[42,103]),('rail_base',[232,-122,286],[26,70])]:
        X.SubElement(b,'geom',name=name,type='cylinder',pos=mm(pos),size=mm(size),group='0',rgba='0 0 0 0')
    output(root,HERE/'meter_dock.xml')

def arena():
    """Use LIBERO's arena loader and table dimensions, reskin this new task only."""
    path=LOCAL/f'lab_style_{__import__("os").getpid()}.xml'
    if path.exists():return str(path)
    base=ROOT/'assets'/'scenes'/'libero_kitchen_tabletop_base_style.xml'
    root=X.parse(base).getroot();aset=root.find('asset');world=root.find('worldbody')
    for g in list(world):
        if g.tag=='light' or (g.tag=='geom' and g.get('name')!='floor'):world.remove(g)
    for q in list(aset):
        if q.get('name') in ('texplane','tex-wall','floorplane','walls_mat'):
            if q.get('file'):q.set('file',str((base.parent/q.get('file')).resolve()))
        elif q.get('type')!='skybox':aset.remove(q)
    for n,c in [('table_texture','bench'),('table_legs','graphite'),('wall','wall'),('shelf','shelf'),('line','fog'),('base','pale')]:
        X.SubElement(aset,'material',name=n,rgba=rgba(c),specular='.09',shininess='.2')
    def shape(name,mat,xyz0,size):
        X.SubElement(world,'geom',name='bg_'+name,type='box',pos=xyz(xyz0),size=xyz(size),material=mat,group='1',conaffinity='0',contype='0')
    shape('back','wall',(0,.69,1.1),(2,.025,1.1))
    shape('side','wall',(1.05,0,1.1),(.025,2,1.1))
    for i in range(12):
        shape('v'+str(i),'line',(.18*i-1,.663,1.28),(.0008,.0009,.45))
        shape('r'+str(i),'line',(1.023,.18*i-1,1.28),(.0009,.0008,.45))
    for i in range(5):
        shape('h'+str(i),'line',(0,.663,.90+i*.18),(1.04,.0009,.0008))
        shape('s'+str(i),'line',(1.023,0,.90+i*.18),(.0009,1,.0008))
    shape('counter','base',(0,.618,.88),(1.02,.044,.023))
    shape('backrail','base',(0,.648,.926),(1.02,.009,.034))
    shape('basetile','shelf',(0,.635,.958),(1.02,.016,.004))
    for i in range(6):
        x=i*.33-.825
        shape('panel'+str(i),'shelf',(x,.56,1.66),(.164,.10,.22))
        shape('handle'+str(i),'base',(x,.453,1.46),(.051,.009,.003))
    for name,pos,di,power,spec,sh in [
        ('day',(1.6,-1.8,3.4),(-.53,.65,-1.),(.45,.46,.47),(.3,.3,.3),'true'),
        ('bounce',(-1.4,.75,2.5),(.8,-.25,-1.),(.22,.23,.24),(.2,.22,.25),'false'),
        ('rim',(.5,1.2,1.7),(-.3,-.9,-.4),(.17,.18,.2),(.36,.38,.41),'false')]:
        X.SubElement(world,'light',name=name,directional='true',pos=xyz(pos),dir=xyz(di),diffuse=xyz(power),specular=xyz(spec),castshadow=sh)
    output(root,path)
    return str(path)
if __name__=='__main__':
    build_cell();build_station()
    print('Ready',D)
