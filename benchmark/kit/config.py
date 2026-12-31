from pathlib import Path
import json
import numpy as np
DATA=Path(__file__).with_name('rig.json')
RIG=json.loads(DATA.read_text())
CAM=RIG['camera']
IR=RIG['sense_heat']
SND=RIG['listen']
TAC=RIG['feel_contact']
RGB_PROFILES=RIG['profiles']
def pose(name):
    z=CAM[name]
    return np.array(z['xyz'],float),np.array(z['aim'],float),float(z['vfov'])
def intrinsic(size,fovy):
    w,h=size;f=h*.5/np.tan(np.deg2rad(fovy*.5))
    return np.array([[f,0,(w-1)/2],[0,f,(h-1)/2],[0,0,1.]])
