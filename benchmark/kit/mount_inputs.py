"""Fetch only the separate verification subset used for camera placement."""
from pathlib import Path
from .source_traces import PLAN,acquire,check,entry
import argparse,json,concurrent.futures
DESIGN=json.loads(Path(__file__).with_name('stock_mount_plan.json').read_text())
def fetch(r,p,local):
    prev=PLAN['selected_demos']
    try:
        PLAN['selected_demos']=DESIGN['verification']
        return acquire((r,p,local))
    finally:PLAN['selected_demos']=prev
def run(out,local):
    assert not set(DESIGN['dev']).intersection(DESIGN['verification'])
    out.mkdir(parents=True,exist_ok=True)
    rows=[r for r in PLAN['inventory'] if r['code']]
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        futures=[pool.submit(fetch,r,out,local) for r in rows]
        for f in concurrent.futures.as_completed(futures):print(f.result(),flush=True)
    records=[check(out/(entry(r,i)+'.npz'),r,i) for i in DESIGN['verification'] for r in rows]
    print(len(records),'sequences',sum(m['samples'] for m in records),'commands')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--local',type=Path,default=Path('../Local-Inputs'))
    a=p.parse_args();run(a.out,a.local)
