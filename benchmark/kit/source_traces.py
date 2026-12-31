"""Read a small action + XML slice of a pinned, public HDF5 demonstration.

This reader uses HTTP 206 byte ranges. It never downloads image arrays.
It checks location, byte positions, lengths, the repository's LFS identifier
when present, and a SHA-256 of each selected array. A partial read does NOT
establish a fresh whole-file digest. Existing whole inputs are checked in full.
"""
from pathlib import Path
import json,requests,hashlib,io,os,threading,time,sys,h5py,numpy as np,xml.etree.ElementTree as ET
import argparse,concurrent.futures
HERE=Path(__file__).resolve().parent
PLAN=json.loads((HERE/'task_suite.json').read_text())
BASE='https://huggingface.co/datasets/'+PLAN['repository']+'/resolve/'+PLAN['revision']+'/'
def sha(a):
    return hashlib.sha256(a.encode() if isinstance(a,str) else np.ascontiguousarray(a).tobytes()).hexdigest()
def series(row):return PLAN['selected_demos'] if row['code'] else [0]
def entry(row,demo):return 'task_%03d_demo_%02d'%(row['index'],demo)
def normalized_xml(text):
    root=ET.fromstring(text)
    for el in root.iter():
        if not el.get('file'):continue
        parts=Path(os.path.normpath(el.attrib['file'])).parts
        token=next((x for x in ['robosuite','libero','chiliocosm'] if x in parts),None)
        if token is None or '..' in parts:raise ValueError('unexpected asset name')
        j=max(i for i,k in enumerate(parts) if k==token)
        el.set('file','/'.join(parts[j:]))
    return ET.tostring(root,encoding='unicode')
class RangedFile(io.RawIOBase):
    def __init__(self,row):
        super().__init__()
        self.row=row;self.pos=0;self.cache=[];self.size=row['size']
        self.n=0;self.transferred=0;self.tags=0;self.client=requests.Session()
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.pos
    def seek(self,off,whence=0):
        self.pos=(0 if whence==0 else self.pos if whence==1 else self.size)+off
        if self.pos<0:raise OSError('negative seek')
        return self.pos
    def close(self):
        self.client.close();super().close()
    def readinto(self,b):
        start=self.pos
        length=min(len(b),self.size-start)
        if length<=0:return 0
        if length>4000000:raise OSError('Refusing a nonmetadata range')
        for begin,block in self.cache:
            if begin<=start and start+length<=begin+len(block):
                b[:length]=block[start-begin:start-begin+length];self.pos+=length;return length
        lo=max(0,start-16384)
        target=192*1024 if start<16384 else 512*1024 if length>1024 else 96*1024
        hi=min(self.size-1,max(start+length-1,lo+target-1))
        error=''
        for k in range(6):
            try:
                with self.client.get(BASE+self.row['dataset'],stream=True,timeout=(12,55),
                     headers={'Range':f'bytes={lo}-{hi}','Accept-Encoding':'identity'}) as r:
                    if r.status_code==429:
                        error='HTTP rate limit';time.sleep(max(5,min(125,int(r.headers.get('Retry-After','55')))));continue
                    if r.status_code!=206:raise IOError('Range HTTP status '+str(r.status_code))
                    if r.headers.get('Content-Range')!=f'bytes {lo}-{hi}/{self.size}':raise IOError('Unexpected range')
                    for p in r.history:
                        tag=p.headers.get('x-linked-etag','').strip('"')
                        if tag:
                            if tag!=self.row['lfs_sha256']:raise ValueError('Published object hash changed')
                            self.tags+=1
                    block=r.content
                    if len(block)!=hi-lo+1:raise IOError('Incomplete range')
                    self.cache.append((lo,block));self.transferred+=len(block);self.n+=1
                    b[:length]=block[start-lo:start-lo+length];self.pos+=length
                    return length
            except (requests.RequestException,OSError) as e:
                error=str(e).split('https:')[0][:100]
                if k<5:time.sleep(1.4**k)
        raise IOError(error)
def extract(z,row,demo,dst):
    t=entry(row,demo);ep=z['data/demo_'+str(demo)]
    xml=ep.attrs['model_file'];xml=xml.decode() if isinstance(xml,bytes) else xml
    out=normalized_xml(xml);a=ep['actions'][:];s=ep['states'][:]
    joint=np.column_stack((ep['obs/joint_states'][:],ep['obs/gripper_states'][:]))
    assert len(a)==len(s)==len(joint)>1 and a.shape[1]==7
    assert np.isfinite(a).all() and np.isfinite(s).all()
    n=int(np.sum((s[1:,1:10]==joint[:-1]).all(axis=1)))
    identity=dict(index=row['index'],suite=row['suite'],task=row['task'],episode=demo,source=BASE+row['dataset'],
       source_lfs_sha256=row['lfs_sha256'],samples=len(a),exact_joint_alignment=n,
       possible_joint_alignment=len(a)-1,source_action_sha=sha(a),source_states_sha=sha(s),initial_sha=sha(s[0]),
       source_xml_sha=sha(xml),portable_xml_sha=sha(out))
    tmp=dst/(t+'.tmp.npz')
    np.savez_compressed(tmp,actions=a,initial=s[0],xml=out,metadata=json.dumps(identity,sort_keys=True))
    tmp.replace(dst/(t+'.npz'))
def check(fn,row,demo):
    with np.load(fn,allow_pickle=False) as z:
        h=json.loads(str(z['metadata']))
        assert h['source_lfs_sha256']==row['lfs_sha256'] and h['episode']==demo and h['task']==row['task']
        assert h['source_action_sha']==sha(z['actions']) and h['initial_sha']==sha(z['initial']) and h['portable_xml_sha']==sha(str(z['xml']))
        return h
def acquire(args):
    row,directory,local=args
    dst=Path(directory);logpath=dst/('task_%03d.json'%row['index'])
    ids=series(row)
    need=[]
    for i in ids:
        f=dst/(entry(row,i)+'.npz')
        if f.exists():check(f,row,i)
        else:need.append(i)
    if not need and logpath.exists():return json.loads(logpath.read_text())
    key={'T1':'front','G1':'drawer','G3':'stove'}.get(row['code'])
    source=Path(local)/(str(key)+'.hdf5')
    if not source.exists():source=Path(local)/row['dataset']
    t=time.perf_counter()
    prev=json.loads(logpath.read_text()) if logpath.is_file() else {}
    if source.is_file():
        with source.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==row['lfs_sha256']
        with h5py.File(source,'r') as f:
            for i in need:extract(f,row,i,dst)
        stats=dict(read='verified whole input',ranges=0,bytes=0,headers=0)
    else:
        with RangedFile(row) as raw:
            with h5py.File(raw,'r') as f:
                for i in need:extract(f,row,i,dst)
            stats=dict(read='partial HTTP 206',ranges=raw.n+prev.get('ranges',0),bytes=raw.transferred+prev.get('bytes',0),headers=raw.tags+prev.get('headers',0))
    stats.update(index=row['index'],code=row['code'],demos=ids,seconds=round(time.perf_counter()-t,2))
    logpath.write_text(json.dumps(stats,indent=1)+'\n')
    return stats
def run(opt):
    rows=PLAN['inventory']
    if opt.jobs:
        keys=set(opt.jobs);rows=[r for r in rows if str(r['index']) in keys or r['code'] in keys]
    rows=sorted(rows,key=lambda r:(not r['code'],r['index']))
    assert rows
    dst=Path(opt.out);dst.mkdir(exist_ok=True,parents=True)
    if not opt.verify:
        assert 1<=opt.workers<=5
        with concurrent.futures.ProcessPoolExecutor(opt.workers) as pool:
            todo={pool.submit(acquire,(row,dst,opt.local)):row for row in rows}
            failed=[]
            for f in concurrent.futures.as_completed(todo):
                r=todo[f]
                try:
                    z=f.result();print(z['index'],z['code'],z['ranges'],z['bytes'],z['headers'],z['seconds'],flush=True)
                except Exception as e:print('ERROR',r['index'],type(e).__name__,str(e)[:130],flush=True);failed.append(r['index'])
            if failed:raise RuntimeError(str(failed))
    data=[check(dst/(entry(r,i)+'.npz'),r,i) for r in rows for i in series(r)]
    print('Verified',len(rows),'tasks',len(data),'distinct demos',sum(r['samples'] for r in data),'commands',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',default='data/traces');p.add_argument('--local',default='../Local-Inputs')
    p.add_argument('--jobs',nargs='+');p.add_argument('--workers',type=int,default=3);p.add_argument('--verify',action='store_true')
    run(p.parse_args())
