"""Geometry-only presentation export. Physical simulation remains the sole source of transforms."""
import json,numpy as np,mujoco as mj
from pathlib import Path
def camera(m,d,j):
    j=m.cam(j).id if isinstance(j,str) else j
    R=d.cam_xmat[j].reshape(3,3)
    return dict(xyz=d.cam_xpos[j].tolist(),forward=(-R[:,2]).tolist(),up=R[:,1].tolist(),vfov=float(m.cam_fovy[j]))
def configured(q):
    ans=dict(q);ans['forward']=(np.array(q['aim'])-q['xyz']).tolist();return ans
class Export:
    def __init__(self,m,d,folder,code,group,dt,frame,setup):
        self.folder=Path(folder)/code
        self.folder.mkdir(parents=True,exist_ok=True)
        self.frames=[];self.named=[];self.m=m;self.d=d;self.items=[];self.ids=[]
        self.record=dict(code=code,frame=int(frame),dt=dt,geometry=self.items,setup=setup)
        buffers={}
        for j in range(m.ngeom):
            if m.geom_group[j]!=group:continue
            k=m.geom_matid[j];col=m.mat_rgba[k] if k>=0 else m.geom_rgba[j]
            if col[-1]<.01:continue
            name=m.geom(j).name or '';body=m.body(m.geom_bodyid[j]).name or ''
            if name=='floor' or name.startswith('bg_') or body=='mount0_pedestal':continue
            t=mj.mjtGeom(m.geom_type[j]).name.replace('mjGEOM_','')
            o=dict(id=j,name=name,body=body,kind=t,colour=col.tolist(),material=m.material(k).name if k>=0 else '',size=m.geom_size[j].tolist())
            if t=='MESH':
                ix=m.geom_dataid[j];a=m.mesh_vertadr[ix];b=m.mesh_faceadr[ix]
                buffers['v'+str(j)]=m.mesh_vert[a:a+m.mesh_vertnum[ix]].copy()
                buffers['f'+str(j)]=m.mesh_face[b:b+m.mesh_facenum[ix]].copy()
                o['mesh']=m.mesh(ix).name
            self.items.append(o);self.ids.append(j)
        self.buffers=buffers
    def push(self,markers):
        self.frames.append(np.column_stack((self.d.geom_xpos[self.ids],self.d.geom_xmat[self.ids])))
        self.named.append(markers)
    def finish(self):
        self.record['markers']=self.named
        self.record['frames']=len(self.frames)
        self.buffers['frames']=np.array(self.frames)
        np.savez_compressed(self.folder/'geometry.npz',**self.buffers)
        (self.folder/'scene.json').write_text(json.dumps(self.record,separators=(',',':'))+'\n')
        print(self.record['code'],len(self.items),len(self.frames),flush=True)

