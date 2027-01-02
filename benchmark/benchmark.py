"""Explicit entry point for the benchmark. Listing never imports MuJoCo."""
import json,os,sys,argparse
from pathlib import Path
from kit.contracts import (spec as read_spec, resolve as resolve_contract, geometry_for,
                           touch_schema, profile_for, LIBERO_RESOLUTIONS)
root=Path(__file__).resolve().parent
def load(name):return json.loads((root/name).read_text(encoding='utf-8'))
def resolve(key):
    if key.upper() in ('M3L','HEAT','LAB'):
        return dict(m3l='M3L',heat='Heat',lab='lab')[key.lower()],None
    rows=load('kit/task_suite.json')['inventory']
    found=[x for x in rows if key and (key==str(x['index']) or key.upper()==x['code'] or key==x['task'])]
    if len(found)!=1:raise SystemExit('과제 코드나 번호를 확인하세요. bash benchmark.sh list')
    return 'LIBERO',found[0]
def main():
    parser=argparse.ArgumentParser(description='Sensor Skillbook · benchmark setup')
    sub=parser.add_subparsers(dest='cmd',required=True)
    sub.add_parser('list').add_argument('--selected',action='store_true')
    for op in ('info','open'):
        arg=sub.add_parser(op);arg.add_argument('task')
        arg.add_argument('--demo',type=int);arg.add_argument('--layout',type=int,default=None)
        arg.add_argument('--mode',choices=list('ABCE'),default='A')
        arg.add_argument('--resolution',type=int,choices=LIBERO_RESOLUTIONS,
                         help='LIBERO 외부 RGB 2대, 손목 RGB와 깊이의 한 변 (기본 256, 비교 128)')
        arg.add_argument('--geometry',choices=['auto','stock','fitted','compliant'],default='auto')
        arg.add_argument('--seed',type=int);arg.add_argument('--goal',type=int);arg.add_argument('--endpoint',type=int)
        arg.add_argument('--tactile',choices=['auto',*load('benchmark.json')['touch_formats']],default='auto')
        arg.add_argument('--fixed',help='B 모드의 고정 센서 목록. 쉼표로 구분')
        arg.add_argument('--out',type=Path)
    a=parser.parse_args()
    ko=load('kit/task_korean.json')
    if a.cmd=='list':
        for label,obj in sorted(ko.items(),key=lambda item:item[1]['idx']):
            if not a.selected or obj['code']:
                print('%3d  %-3s  %s'%(obj['idx'],obj['code'] or '—',obj['ko']))
        return
    group,row=resolve(a.task)
    config=read_spec()
    try:
        profile=profile_for(config,group,a.resolution)
        a.geometry=geometry_for(config,group,a.geometry)
        a.tactile,fixed=resolve_contract(config,group,a.mode,a.geometry,a.tactile,a.fixed)
    except ValueError as e:parser.error(str(e))
    k='m3l-api' if group=='M3L' else 'api'
    args=['bash','run.sh',k,'--contract','--mode',a.mode,'--format',a.tactile]
    if a.mode=='B':args+=['--fixed',','.join(fixed)]
    cfg={'version':config['version'],'profile':group,'mode':a.mode,'sensors':config['channels'],'detail':profile,
         'tactile':touch_schema(config,group),'geometry':a.geometry,'access':config['access']}
    if a.mode=='B':cfg['fixed']=list(fixed)
    if group=='M3L':
        if a.geometry!='stock' or any(v is not None for v in (a.layout,a.demo,a.goal,a.endpoint)):
            parser.error('M3L에는 원본 집게와 --seed만 사용합니다.')
        args+=['--profile','seven','--seed',str(20101 if a.seed is None else a.seed)]
    else:
        args+=['--domain',profile['domain'],'--geometry',a.geometry,'--near-mm',str(profile['depth_mm'][0])]
        if group=='LIBERO':
            if a.goal is not None or a.endpoint is not None or a.seed is not None:parser.error('LIBERO는 --layout 또는 --demo로 시작합니다.')
            cfg.update(identifier=row['task'],suite=row['suite'],title=ko[row['task']]['ko'],code=row['code'],index=row['index'])
            args+=['--code',str(row['index']),'--view-b','high_left','--resolution',str(profile['resolution'])]
            if a.demo is not None:
                if a.layout is not None or a.demo not in (list(range(0,50,5)) if row['code'] else [0]):parser.error('사용할 수 없는 시연 번호 또는 --layout과 중복')
                if not (root/'reference/stock_contact/traces'/('task_%03d_demo_%02d.npz'%(row['index'],a.demo))).exists():parser.error('시연 파일을 찾을 수 없습니다.')
                args+=['--demo',str(a.demo)]
            else:
                layout=0 if a.layout is None else a.layout
                if not 0<=layout<50:parser.error('0~49 중 하나를 지정하세요.')
                args+=['--layout',str(layout)]
        else:
            if a.demo is not None:parser.error('이 환경에는 --demo를 적용할 수 없습니다.')
            goal=0 if a.goal is None else a.goal
            if group=='Heat':
                layout=0 if a.layout is None else a.layout
                if not 0<=layout<50 or goal not in (0,1,2) or a.endpoint is not None or a.seed is not None:parser.error('Heat는 --layout 0~49, --goal 0~2를 사용합니다.')
                args+=['--layout',str(layout),'--goal',str(goal)]
            else:
                if goal not in (0,1) or a.layout is not None or a.endpoint not in (None,2,3,4,5):parser.error('lab은 --seed, --goal 0~1을 사용합니다.')
                args+=['--seed',str(a.seed if a.seed is not None else 321),'--goal',str(goal)]
                if a.endpoint is not None:args+=['--endpoint',str(a.endpoint)]
    if a.out:args+=['--out',str(a.out)]
    if a.cmd=='info':
        cfg['command_if_opened']=args
        print(json.dumps(cfg,ensure_ascii=False,indent=2));return
    os.chdir(root);os.execvp('bash',args)
if __name__=='__main__':main()
