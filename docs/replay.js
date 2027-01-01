/* The displayed windows are subsets of the same unfiltered 500 Hz recordings. */
'use strict';
(()=>{
const reports=window.replayedWindows;
const title={L2:'서랍과 그릇',Heat:'따뜻한 그릇',R93:'주스 팩',R56:'그릇 쌓기',R86:'수프 캔'};
const note={
 L2:'4.506초에 9.73 N, 4.534초에 10.27 N이 기록됐습니다.',
 Heat:'4.206초에 0.64 N, 4.228초에 1.23 N이 기록됐습니다.',
 R93:'주스 팩이 바구니에 닿았습니다. 왼쪽 패드 힘은 19.98 N에서 86.67 N으로 커졌다가 32.52 N으로 줄었습니다.',
 R56:'검은 그릇 두 개가 부딪쳤습니다. 왼쪽 패드 힘은 0 N에서 66.41 N으로 뛰고 다음 시점에 28.00 N이 됐습니다.',
 R86:'오른쪽 패드가 탁자 위의 캔에 닿았습니다. 힘은 0 N에서 65.13 N으로 뛰고 다음 시점에 5.59 N이 됐습니다.'
};
const time=t=>(t/500).toFixed(3)+'초';
const num=x=>x===0?'0':x<.005?'<0.005':x.toFixed(2);
const el=(type,classes,text)=>{
 const item=document.createElement(type);
 if(classes)item.className=classes;
 if(text)item.textContent=text;
 return item;
};
function interactive(host){
 const choices=host.dataset.example.split(' '), decimate=host.dataset.decimate==='yes';
 let code=choices[0],every=1;
 const head=el('div','choiceLine'),tabs=el('div','buttons'),rates=el('div','buttons');
 for(const [set,label] of [[tabs,'시연 고르기'],[rates,'읽는 간격']]){
  set.setAttribute('role','group');set.setAttribute('aria-label',label);
 }
 for(const c of choices){
  const b=el('button','',title[c]);b.type='button';b.dataset.case=c;
  b.onclick=()=>{code=c;paint()};tabs.append(b);
 }
 for(const k of [1,5]){
  const b=el('button','',k*2+' ms');b.type='button';b.dataset.period=k;
  b.onclick=()=>{every=k;paint()};rates.append(b);
 }
 head.append(tabs);
 if(decimate)head.append(rates);
 const plate=el('div','plotWrap'),chart=el('div','samples'),fixed=el('div','axis');
 const banner=el('div','keyForce'),message=el('p','eventNote'),open=el('a','pointLink');
 const image=el('div','eventPose'),view=el('div','renderPanel');
 const under=el('div','eventMeta'),clock=el('span','eventClock');
 const detail=el('div','eventDetail');
 under.append(clock,open);
 plate.append(banner,chart,fixed);
 detail.append(plate,view);
 host.append(head,detail,message,under);
 message.setAttribute('aria-live','polite');
 function paint(){
  const row=reports[code],left=row.side===0,pick=row.tick-row.start;
  const vs=row.force_N.map(v=>v[row.side]);
  const peak=Math.max(...vs), axis=Math.max(1,Math.ceil(peak*(peak<5?2:.2))/(peak<5?2:.2));
  const drawn=vs.map((v,j)=>j%every?null:v);
  const selected=Math.max(...drawn.filter(v=>v!=null));
  for(const b of tabs.children)b.setAttribute('aria-pressed',String(b.dataset.case===code));
  for(const b of rates.children)b.setAttribute('aria-pressed',String(+b.dataset.period===every));
  host.dataset.active=code;host.dataset.ms=String(every*2);
  const where='index.html?scene='+code+'&geometry=compliant&tick=';
  const label=(left?'왼쪽':'오른쪽')+' 패드';
  banner.replaceChildren(el('b','',label+' · '+every*2+' ms 간격'), el('strong','', '최대 '+num(selected)+' N'));
  chart.replaceChildren();chart.classList.toggle('rightPad',!left);
  chart.setAttribute('aria-label',title[code]+' '+label+' 합력, 각 시점의 시연 열기');
  for(const r of [0,.5,1]){
   const value=axis*r;
   const rule=el('div','gridRule');
   rule.style.bottom=(r*100)+'%';
   rule.append(el('span','',String(+value.toFixed(2))));
   chart.append(rule);
  }
  let first=0;
  for(let j=0;j<=25;j++){
   const v=drawn[j];if(v===null)continue;
   const a=el('a','stem');a.href=where+(row.start+j)+'#streams';
   a.style.left=(4*j)+'%';a.style.setProperty('--rise',v/axis*100+'%');
   a.title=time(row.start+j)+' · '+num(v)+' N';
   a.setAttribute('aria-label',a.title+' 시연 열기');
   if(j===pick||!first){a.tabIndex=0;first=1}else a.tabIndex=-1;
   a.onkeydown=e=>{
    if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
    const aim=e.key==='Home'?0:e.key==='End'?25:j+(e.key==='ArrowLeft'?-every:every);
    const next=chart.querySelector('[data-j="'+aim+'"]');
    if(next){a.tabIndex=-1;next.tabIndex=0;next.focus()}
    e.preventDefault();
   };
   a.dataset.j=j;
   const line=el('i','');
   if(v>0&&(j===pick||decimate))line.append(el('span','value',num(v)));
   a.append(line);chart.append(a);
  }
  fixed.replaceChildren(el('span','',time(row.start)),el('span','','50 ms'),el('span','',time(row.start+25)));
  const cam=decimate?'w':'b',column=decimate?3:2;
  image.replaceChildren();
  const shot=el('img','');shot.alt=title[code]+' 접촉 순간의 보조 렌더링';
  shot.src='media/replay/'+code+'-'+row.tick+'-'+cam+'.png';
  image.classList.toggle('landscape',decimate);image.append(shot);
  for(const p of row.poses){
   const xy=p[column];if(p[0]!==row.side||!xy)continue;
   const circle=el('i',left?'projected':'projected orange');
   circle.style.left=xy[0]*100+'%';circle.style.top=xy[1]*100+'%';image.append(circle);
  }
  view.replaceChildren(image,el('span','',time(row.tick)+' · '+(decimate?'손목':'외부 B')+' 보조 렌더'));
  if(decimate&&every===5){
   message.textContent='같은 기록에서 10 ms마다 읽은 여섯 값은 모두 0 N입니다. 2 ms를 누르면 그 사이에 기록된 두 번의 접촉을 볼 수 있습니다.';
  }else message.textContent=note[code];
  clock.textContent='원은 패드 접촉 중심입니다. 보조 렌더는 센서 입력에서 제외했습니다.';
  open.textContent=time(row.tick)+' 시연 보기 ↗';open.href=where+row.tick+'#streams';
 }
 paint();
}
for(const box of document.querySelectorAll('.demostrip'))interactive(box);
})();
