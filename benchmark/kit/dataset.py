"""Optional, pinned LIBERO demonstration. One task, read-only on analysis."""
from pathlib import Path
import hashlib,sys
from .bench import BOWLS
REV='f13aa24a3da8c43c7225569f28c562979fa0e35a'
REPO='yifengzhu-hf/LIBERO-datasets'
NAME='libero_90/'+BOWLS[0]+'_demo.hdf5'
URL=f'https://huggingface.co/datasets/{REPO}/resolve/{REV}/{NAME}'
SIZE=690757233
SHA='77c5479b280d4bdc8c7c3bad72d9a287ed1a3a1f765104c495b9100c47f41588'
def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fetch(path):
    import requests
    p=Path(path)
    if p.exists():
        if digest(p)!=SHA:raise ValueError('Different file already present')
        return p
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_suffix('.download')
    h=hashlib.sha256()
    with requests.get(URL,stream=True,timeout=(20,90)) as r:
        if r.status_code!=200:raise RuntimeError(f'HTTP {r.status_code}. File download incomplete.')
        with tmp.open('wb') as out:
            for i,buf in enumerate(r.iter_content(1024*1024)):
                out.write(buf);h.update(buf)
                if i%50==0:print(out.tell(),flush=True)
    if tmp.stat().st_size!=SIZE or h.hexdigest()!=SHA:raise ValueError('Wrong length or file hash')
    tmp.replace(p)
    return p
if __name__=='__main__':
    print(fetch(sys.argv[1] if len(sys.argv)>1 else 'data/front.hdf5'))
