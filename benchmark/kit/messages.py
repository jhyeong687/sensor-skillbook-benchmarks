"""Shared JSON/NumPy envelope helpers. No simulator or evaluator fields."""
from pathlib import Path
import os,json,numpy as np,sys
def parse_alias(inp):
    if type(inp)!=dict:raise ValueError('One JSON object per line')
    req=inp.copy()
    if 'skill' in req:
        if 'op' in req:raise ValueError('Use op or skill, not both')
        name=req.pop('skill')
        if name in ('begin','move','move_to','set_grip','finish','give_up'):
            req['op']=name
        else:req.update(op='observe',name=name)
    return req
def attach_data(public,packet,directory=None,materialize=True):
    out={}
    for name,record in packet.items():
        x=np.ascontiguousarray(record['value']);out[name]=x
        tag={k:v for k,v in record.items() if k!='value'}
        tag.update(dtype=str(x.dtype),shape=list(x.shape),age_s=round(public['simulation_s']-record['t_s'],8))
        if not np.isfinite(x).all() or tag['age_s']<0:raise ValueError('Invalid observation')
        if any(t>public['simulation_s']+1e-8 for t in tag.get('sample_times_s',())):raise ValueError('Future tactile sample')
        public['sensors'][name]=tag
    public['raw_bytes']=sum(q.nbytes for q in out.values())
    if out and directory is not None and materialize:
        name=f"observation_{public['id']:04}.npz"
        np.savez(Path(directory)/name,**out)
        public['file']=name
    return public,out
def stdio(factory,directory=None):
    # Route simulator library text to stderr, single valid JSON record on stdout.
    sys.stdout.flush()
    with os.fdopen(os.dup(1),'w',buffering=1) as public:
        os.dup2(2,1)
        with factory() as e:
            for line in sys.stdin:
                try:
                    req=json.loads(line);x,_=e.handle(req)
                    response=json.dumps(x,ensure_ascii=False,allow_nan=False)
                    if directory is not None:
                        with open(Path(directory)/'session.jsonl','a') as fp:
                            fp.write(json.dumps({'request':req,'response':x},ensure_ascii=False)+'\n')
                    public.write(response+'\n')
                except (IndexError,KeyError,ValueError,TypeError,OverflowError) as exc:
                    public.write(json.dumps(dict(error=str(exc)))+'\n')
                if e.finished:break
