"""Validate the exact LIBERO archive and make a local, project-only setup."""
from pathlib import Path
import os,sys,hashlib,tarfile,shutil,tempfile
REV='8f1084e3132a39270c3a13ebe37270a43ece2a01'
SHA='05ffcf8349b2e7ef31b038451253d76ca757debbf88c3a0c1de569ca38a80b14'
URL=f'https://codeload.github.com/Lifelong-Robot-Learning/LIBERO/tar.gz/{REV}'
ROOT=Path(__file__).resolve().parent
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def unpack():
    folder=ROOT/'ext'
    folder.mkdir(exist_ok=True)
    name='LIBERO-'+REV
    dest=folder/name
    if dest.exists():
        if not (dest/'libero/libero/envs/env_wrapper.py').is_file():raise ValueError(f'Unexpected existing folder {dest}')
        print('Existing LIBERO source found. Static asset hashes are checked with the manifest.')
    else:
        f=ROOT.parent/'Local-Inputs'/'LIBERO-8f1084e.tar.gz'
        if 'LIBERO_ARCHIVE' in os.environ:f=Path(os.environ['LIBERO_ARCHIVE'])
        elif not f.is_file():f=folder/'LIBERO-8f1084e.tar.gz'
        if not f.exists():
            import requests
            print('Downloading a pinned public LIBERO source snapshot (about 232 MiB).')
            f.parent.mkdir(exist_ok=True,parents=True)
            with tempfile.NamedTemporaryFile(dir=f.parent,delete=False) as tmp,requests.get(URL,stream=True,timeout=(30,180)) as r:
                r.raise_for_status()
                for block in r.iter_content(1024*1024):tmp.write(block)
            new=Path(tmp.name)
            if digest(new)!=SHA:raise ValueError('LIBERO SHA-256 mismatch. Obtain the pinned snapshot.')
            new.rename(f)
        if digest(f)!=SHA:raise ValueError('LIBERO checksum mismatch. Existing archive was not changed.')
        with tempfile.TemporaryDirectory(dir=folder) as tmp,tarfile.open(f,'r:gz') as raw:
            for item in raw.getmembers():
                v=Path(item.name)
                if v.parts[:1]!=(name,) or '..' in v.parts or not(item.isfile() or item.isdir()):raise ValueError('Unexpected archive member '+item.name)
            raw.extractall(tmp,filter='data')
            (Path(tmp)/name).rename(dest)
    refs=ROOT/'licenses'/'libero-files.sha256'
    if refs.exists():
        for line in refs.read_text().splitlines():
            code,rel=line.split('  ',1)
            if digest(dest/rel)!=code:raise ValueError('different source file '+rel)
        print('LIBERO source hashes match',len(refs.read_text().splitlines()))
    if os.environ.get('WITH_DEMO')=='1':
        demo=ROOT.parent/'Local-Inputs'/'front.hdf5'
        if not demo.exists():
            from kit.dataset import fetch
            demo=fetch(ROOT/'data/front.hdf5')
        print('Demo path',demo)
if __name__=='__main__':
    if sys.version_info[:2]!=(3,11):raise SystemExit('Use Python 3.11')
    unpack()
