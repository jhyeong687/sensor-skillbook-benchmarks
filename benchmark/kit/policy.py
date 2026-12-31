"""Small public-observation-only controller for KITCHEN_SCENE2; no object state."""
from __future__ import annotations
import numpy as np
import cv2
from scipy.spatial.transform import Rotation as R
from .optics import TOP, FOVY, heat_pixel

def locate(image):
    """Fixed lighting exercise. Detect neutral circular rims and red plate ring."""
    h,w=image.shape[:2]
    f=.5*h/np.tan(np.deg2rad(FOVY/2))
    xy=np.stack(np.indices((h,w)),axis=-1)
    u=xy-np.array([(h-1)*.5,(w-1)*.5])
    table=u/f*(TOP[2]-.951)+TOP[:2]
    roi=(np.abs(table[:,:,0])<.243)&(table[:,:,1]>-.10)&(table[:,:,1]<.302)
    gray=np.ptp(image.astype(float),axis=-1)<11
    mask=(roi&gray).astype(np.uint8)
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
    n,_,stats,cen=cv2.connectedComponentsWithStats(mask)
    bowls=[]
    for (_,_,ww,hh,area),(cx,cy) in zip(stats[1:],cen[1:]):
        if 33<ww<62 and 34<hh<62 and area>780:
            bowls.append((np.array([cy+.5-h*.5,cx+.5-w*.5])/f*(TOP[2]-.953)+TOP[:2]))
    r,g,b=image.transpose(2,0,1).astype(float)
    ring=(r-g>32)&(g-b<13)&(np.abs(table[:,:,0])<.102)&(np.abs(table[:,:,1])<.106)
    if len(bowls)>0: bowls=[pos for pos in bowls if np.linalg.norm(pos)>.10]
    if len(bowls)!=3 or ring.sum()<20: raise ValueError(f'visual localization failure: {len(bowls)} gray rims, {ring.sum()} red pixels')
    # midpoint of the red ring bounding box, not its (potentially biased) colour centroid
    points=u[ring]
    plate=(points.min(0)+points.max(0))*.5/f*(TOP[2]-.914)+TOP[:2]
    return np.array(sorted(bowls,key=lambda p:-p[0])),plate

def read_thermal(bowls,frame):
    pixels=heat_pixel(bowls)
    yy,xx=np.indices(frame.shape)
    return np.array([np.median(frame[(xx-u)**2+(yy-v)**2<=1.6**2]) for u,v in pixels])

def select_bowl(bowls,frame,mode):
    if mode=='warmest':return int(np.argmax(read_thermal(bowls,frame)))
    if mode=='coolest':return int(np.argmin(read_thermal(bowls,frame)))
    return ['front','middle','back'].index(mode)

def waypoints(xy,plate,slot):
    # A short tilt keeps the Panda away from the elbow limit at the far rim.
    if slot==0:dx,dy,pitch,yaw=-.038,-.023,-.14,-np.pi/3
    else:dx,dy,pitch,yaw=0.,.046,0.,0.
    p=np.r_[xy,.8985]+[dx,dy,.039]
    q=np.r_[plate,.908]+[dx,dy,.039]
    rot=R.from_euler('y',pitch)*R.from_euler('z',yaw)*R.from_quat([1.,0.,0.,0.])
    phases=[(p+[0,0,.132],40,-1,'above'), (p+[0,0,.04],20,-1,'near'),
            (p,16,-1,'descend'),(p,22,1,'close'),(p+[0,0,.135],26,1,'lift'),
            (q+[0,0,.135],36,1,'carry'),(q+[0,0,.03],21,1,'lower'),
            (q+[0,0,.006],10,1,'seat'),(q+[0,0,.009],18,-1,'release'),
            (q+[0,0,.145],25,-1,'withdraw')]
    return rot, phases

def control(proprio,rot,target,g):
    current=R.from_quat(proprio['robot0_eef_quat'])
    dr=(rot*current.inv()).as_rotvec()
    return np.r_[np.clip(18*(target-proprio['robot0_eef_pos']),-.8,.8), np.clip(1.8*dr,-.3,.3),g]

def proprio(obs):
    return {k:np.array(obs[k],copy=True) for k in ['robot0_eef_pos','robot0_eef_quat','robot0_gripper_qpos']}
