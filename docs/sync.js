'use strict';
(()=>{
 const pick=$('syncPick'),panel=$('syncPanel'),vid=$('syncVideo'),mark=$('syncMarks'),map=$('syncMap'),mask=$('syncOverlay');
 const seek=$('syncSeek'),pads=[$('syncLeft'),$('syncRight')],wait=$('syncLoading'),rate=$('syncRate');
 const title=Object.fromEntries(PANEL.tasks.map(r=>[r.code,r.label_ko]));
 Object.assign(title,{Heat:'온도가 높은 그릇 고르기',lab:'시료 측정과 버튼 누르기',20100:'핀 삽입 · 시연 A',20101:'핀 삽입 · 시연 B',20102:'핀 삽입 · 시연 C'});
 for(const [group,codes] of [['LIBERO',['O1','O2','G1','G2','G3','G4','S1','S2','L1','L2','K1','K2','T1','T2','T3']],['M3L의 삽입 환경',['20100','20101','20102']],['온도 실험',['Heat','lab']]]){
   const opt=document.createElement('optgroup');opt.label=group;
   for(const k of codes)opt.append(new Option((k.length===2?k+' · ':'')+title[k],k));
   pick.append(opt)
 }
 const reduce=matchMedia('(prefers-reduced-motion: reduce)');
 const update=(k,v)=>{$('sync'+k).textContent=v};
 const colors=['#1675ff','#f8791d','#8c43f1'];
 let file=null,pos=0,prop='stock',touch='cells',axis='n',which=-1,tag=0,loaded=false,show=false,auto=true,seen=false,pending=0,requested=null,preload=false;
 let grid=new Float32Array(6144),limits=[24,12];
 const options=new URLSearchParams(location.search);
 if([...pick.options].some(q=>q.value===options.get('scene')))pick.value=options.get('scene');
 function sound(){
   update('Sound',vid.muted?'소리 켜기':'소리 끄기');
   $('syncSound').setAttribute('aria-pressed',String(!vid.muted))
 }
 function legend(){
   if(!file)return;
   const m=file.profile==='m3l',k=pick.value,extra=['Heat','lab'].includes(k);
   const label=extra?'추가 과제':m?'별도 삽입 과제':'LIBERO · 시연 0';
   update('Check',label+'  /  '+(file.terminal?'마지막에 목표 충족':'마지막에 목표 미충족'));
   update('Resolution',m?'외부 A는 원래 64×64, 보조 B와 손목·깊이는 128×128이다. 동작 간격은 22ms이고 깊이 유효 범위는 70~500mm다. 표시는 양쪽 패드의 실제 1,024개 충돌 칸과 원래 각도 지도 중 선택한다.':
    (extra?'외부 A는 위에서, B는 '+(k==='lab'?'오른쪽':'사선')+'에서 본다. 영상은 384×288, 깊이는 195~2,000mm다.':'외부 A와 손목은 공개 시연의 시점을 유지했다. 보조 B는 왼쪽 위다. 영상은 128×128, 깊이는 70~2,000mm다.')+' 동작과 영상은 20Hz다. 100Hz로 읽은 패드에서 매 동작 경계에 해당하는 한 시점을 표시한다.');
   update('ForceScale',(m?(touch==='cells'?'각 칸은 약 0.69×1.17mm다.':'각도 지도는 시야를 32칸씩 나눈다. 한 칸이 차지하는 실제 크기는 거리에 따라 달라진다.'):'패드 한 면은 16×16mm다. 모든 면의 접촉을 0.5mm 간격으로 투영했다.')+' 칸의 색은 합력 성분의 제곱근에 맞춰 밝아진다. 녹색에서 노란색으로 갈수록 '+(axis==='n'?'양의 수직력이 크다. 파란색은 음의 방향이다.':'전단력의 크기가 크다.')+' 주황색에 가까운 최대 밝기는 '+limits[axis==='n'?0:1]+'N 이상이다. 숫자는 색상 상한을 적용하기 전의 값이다.');
   const comment=m?'이미 핀을 잡은 채 시작한다. 얇은 두 줄은 길고 좁은 파지부의 접촉이다. 같은 힘이라도 각도별로 모은 칸과 실제 충돌체의 칸이 다르다. 접촉만으로 삽입이 끝났다고 판정할 수 없다.':
   k==='lab'?'측정 버튼을 누른 뒤 열화상에 변화가 나타나기까지 시간이 걸린다. 플런저와 용기가 손의 어느 부분에 닿는지 구분해 보자.':
   k==='Heat'?'모양이 같은 세 그릇의 온도만 다르게 설정했다. 위치나 그릇의 색으로 답을 고르지 못하도록 가장 따뜻한 위치를 바꾼다.':
   ['G1','K1','G2'].includes(k)?'손가락 몸체가 물체를 밀거나 걸면 패드 값이 0이어도 동작이 진행된다. 보라색 표시로 패드 바깥의 접촉을 구분했다.':
   k.startsWith('T')?'이 원본 과제에서는 위치를 보고 그릇을 고른다. 열화상이 가장 뜨거운 그릇을 알려 주는 조건은 ‘온도 실험’의 별도 시연에만 적용했다.':
   '영상의 표시와 패드의 칸은 같은 물리 시점에서 계산했다. 손에 가려진 순간에도 무엇을 어느 쪽으로 잡았는지 확인할 수 있다.';
   update('Story',comment+(m?'':file.profile==='stock'?' 원본 시연과 같은 충돌 형상을 썼다.':' 손이 닿는 물체의 충돌 형상을 보이는 표면에 맞춰 다시 만들었다. 명령이 같아도 접촉 이후 궤적과 성공 여부가 바뀔 수 있다.'));
   const link=$('syncDetail');
   link.href=m?'touch.html?clip='+k:k==='Heat'?'#heat':k==='lab'?'#assay':'tasks.html?case='+k;
   link.textContent=m?'삽입 촉각 자세히 보기 ↗':k==='Heat'?'온도 대조 실험 보기 ↓':k==='lab'?'실험대 세팅 보기 ↓':'이 과제의 다른 시연 ↗'
 }
 function overlay(){
  if(!file)return;
  const c=mask.getContext('2d'),w=mask.width/2,h=mask.height/2;c.clearRect(0,0,w*2,h*2);
  if(!mark.checked)return;
  function ring(x,y,color,small){
    const r=small?6:11;c.beginPath();c.arc(x,y,r,0,Math.PI*2);
    c.strokeStyle='#082341ad';c.lineWidth=9;c.stroke();c.strokeStyle='#fff';c.lineWidth=7;c.stroke();
    c.strokeStyle=color;c.lineWidth=4;c.stroke();c.fillStyle=color;c.beginPath();c.arc(x,y,3,0,Math.PI*2);c.fill()
  }
  let ev=file.events[pos];
  for(const a of ev[5]){
   const [kind]=a;
   for(let j=0;j<3;j++){
    const xy=a[j+2];if(!xy)continue;
    let x=(xy[0]+(j===1?1:0))*w,y=(xy[1]+(j===2?1:0))*h;
    ring(x,y,colors[Math.min(kind,2)],kind>1)
   }
  }
  if(which>=0&&touch==='cells')for(const [n,,xy] of ev[6]||[])if(n===which&&xy)ring(xy[0]*w,(xy[1]+1)*h,'#fff050',true)
 }
 function drawPads(){
  if(!file)return;
  const ev=file.events[pos],base=axis==='n',s=which>>10,idx=which%1024;
  file[touch].read(pos,grid);
  const stats=[0,1].map(j=>sumPad(grid,32,j));
  stats.forEach((a,j)=>{
    let total=base?a.n:Math.hypot(a.u,a.v);
    update('Force'+j,(base?'Σ N  ':'|Σ T|  ')+forceText(total,2)+' N');
    drawPad(pads[j],grid,32,j,a,{mode:axis,drawCentroid:false,arrows:false,maxN:limits[0],maxS:limits[1],selected:s===j?idx:-1})
  });
  if(which<0){
   update('Cell','힘이 있는 칸  '+stats[0].count+'개 · '+stats[1].count+'개   /   패드에서 한 칸 선택');
  }else{
   const j=which*3,qty=(ev[6]||[]).find(v=>v[0]===which);
   const who=touch==='cells'&&qty?' · '+SkillTracks.name(file,qty[1]):'';
   update('Cell',(s?'오른':'왼')+'쪽 ('+(idx%32+1)+', '+((idx>>5)+1)+')'+who+'  /  수직 '+forceText(grid[j+2],3)+' N · 전단 '+forceText(Math.hypot(grid[j],grid[j+1]),3)+' N')
  }
  overlay()
 }
 function waveform(i){
   const c=$('syncWave').getContext('2d'),w=c.canvas.width,h=c.canvas.height;
   c.fillStyle='#f0f5fc';c.fillRect(0,0,w,h);
   c.lineWidth=1.5;c.strokeStyle='#bacde3';c.beginPath();c.moveTo(0,h/2);c.lineTo(w,h/2);
   for(let j=1;j<5;j++){c.moveTo(w*j/5,0);c.lineTo(w*j/5,h)}c.stroke();
   const last=Math.round(i*file.dt*1000);
   c.lineWidth=2;c.strokeStyle='#1658dc';c.beginPath();
   for(let j=Math.max(0,last-250);j<last;j++){
    let x=(250+j-last+.5)*w/250;
    c.moveTo(x,h/2-file.audio[j*2]*h/65536);c.lineTo(x,h/2-file.audio[j*2+1]*h/65536)
   }c.stroke()
 }
 function paint(i,force=false){
  if(!file)return;
  i=fit(i,0,file.n-1);if(i===pos&&!force)return;
  pos=i;seek.value=i;seek.setAttribute('aria-valuetext',i+'번 프레임, '+(i*file.dt).toFixed(3)+'초');
  update('Clock',(i*file.dt).toFixed(3)+' s  ·  #'+i);
  update('Depth','유효 '+Math.round(100*file.goodD[i]/file.width/file.height)+'%');
  const h=file.heat.subarray(i*768,(i+1)*768);thermal($('syncHeat'),h);update('Temp',(Math.max(...h)/10).toFixed(1)+' °C');
  update('Ages','열화상은 32×24칸의 겉보기 온도다. 숫자는 화면 전체의 최댓값이다. 두 부분 화면의 취득 시각은 '+file.pages[i].map(t=>(t/1000).toFixed(3)+'초').join('와 ')+'다. 소리는 현재 시각까지의 합성 신호다. 물체 이름과 접촉 표시는 확인용으로만 쓰인다.');
  update('Track',SkillTracks.detail(file,i));drawPads();waveform(i);
  $('syncPrev').disabled=i===0;$('syncNext').disabled=i===file.n-1
 }
 function step(t){
   if(!file||!loaded)return;
   auto=false;vid.pause();
   t=fit(t,0,file.n-1);requested=t;
   vid.currentTime=(t+.08)*file.dt;
   paint(t,true)
 }
 function play(){if(!loaded)return;if(vid.ended||pos===file.n-1){requested=null;vid.currentTime=0}vid.play().catch(status)}
 function pause(){vid.pause();status()}
 function status(){update('Play',!vid.paused?'멈추기':vid.ended||file&&pos===file.n-1?'다시':'재생')}
 function watch(){
  if(vid.paused||pending||!loaded)return;
  if(vid.requestVideoFrameCallback){
    pending=vid.requestVideoFrameCallback((_,meta)=>{pending=0;if(!vid.seeking&&file&&requested===null)paint(Math.round(meta.mediaTime/file.dt));watch()});
  }else pending=requestAnimationFrame(()=>{pending=0;if(!vid.seeking&&file)paint(Math.floor(vid.currentTime/file.dt+1e-5));watch()})
 }
 function cancel(){
  if(!pending)return;
  if(vid.cancelVideoFrameCallback)vid.cancelVideoFrameCallback(pending);else cancelAnimationFrame(pending);
  pending=0
 }
 function resume(){
   if(!auto||!loaded||!show||document.hidden||reduce.matches||!vid.muted||$('reelsToggle')?.getAttribute('aria-pressed')!=='true')return;
   if(!seen||!vid.ended){seen=true;play()}
 }
 function change(code,keep=false){
  const m=code.startsWith('20'),whichProfile=m?'m3l':prop,my=++tag;
  const id=whichProfile+'_'+code,old=keep?pos:null,paused=vid.paused;
  preload=true;cancel();vid.pause();vid.muted=true;sound();file=null;loaded=false;seen=false;auto=!keep;
  requested=null;which=-1;touch='cells';pressed('#syncSensor',touch);
  $('syncProfile').hidden=m;$('syncSensor').hidden=!m;
  panel.setAttribute('aria-busy','true');wait.hidden=false;wait.textContent='같은 시점의 기록을 불러오는 중';
  mask.getContext('2d').clearRect(0,0,mask.width,mask.height);
  const aspect=['lab','Heat'].includes(code)?4/3:1;
  map.style.aspectRatio=String(aspect);panel.classList.toggle('wide',aspect>1);
  mask.height=Math.round(mask.width/aspect);
  let videoReady=new Promise((resolve,reject)=>{
   vid.onloadeddata=()=>resolve();vid.onerror=()=>reject(Error('시연 영상을 불러오지 못했습니다.'));
  });
  vid.preload='auto';vid.src='media/sync/'+id+'.mp4';vid.load();vid.playbackRate=+rate.value;
  Promise.all([SkillTracks.load(id),videoReady]).then(([x])=>{
   if(my!==tag)return;
   if(Math.abs(vid.duration-x.n*x.dt)>.006)throw Error('영상과 기록 길이를 확인해 주세요.');
   file=x;loaded=true;seek.max=x.n-1;wait.hidden=true;panel.setAttribute('aria-busy','false');
   limits=m?[6,3]:[24,12];legend();
   const start=old??(reduce.matches?x.focus:0);
   paint(start,true);
   if(start)step(start);status();
   if(keep&&!paused)play();else if(!keep)resume();
  }).catch(e=>{if(my!==tag)return;wait.textContent=e.message+' 눌러서 다시 시도';wait.onclick=()=>change(code);console.error(e)})
 }
 vid.onplay=()=>{status();watch()};vid.onplaying=watch;
 vid.onpause=()=>{cancel();if(file&&!vid.seeking&&requested===null)paint(Math.floor(vid.currentTime/file.dt+1e-5));status()};
 vid.onended=()=>{if(file)paint(file.n-1);status()};
 vid.onseeked=()=>{if(file){const r=requested;requested=null;paint(r??Math.floor(vid.currentTime/file.dt+1e-5));status();watch()}};
 seek.oninput=()=>step(+seek.value);
 rate.onchange=()=>vid.playbackRate=+rate.value;
 $('syncPrev').onclick=()=>step(pos-1);$('syncNext').onclick=()=>step(pos+1);
 $('syncPlay').onclick=()=>{auto=false;if(vid.paused)play();else pause()};
 $('syncSound').onclick=()=>{auto=false;vid.muted=!vid.muted;sound();if(!vid.muted&&vid.paused)play()};
 $('syncJump').onclick=()=>{if(file)step(file.focus)};
 mark.onchange=overlay;
 $('syncRig').onclick=()=>{const s=$('tourSelect');if(s&&s.value!==pick.value){s.value=pick.value;s.dispatchEvent(new Event('change'))}};
 pick.onchange=()=>change(pick.value);
 bind('#syncProfile',v=>{if(v!==prop){prop=v;change(pick.value,true)}});
 bind('#syncSensor',v=>{touch=v;which=-1;legend();drawPads()});
 bind('#syncAxis',v=>{axis=v;legend();drawPads()});
 pads.forEach((cv,j)=>{
   cv.onclick=e=>{auto=false;vid.pause();let n=padPointer(cv,32,e)+j*1024;which=n===which?-1:n;drawPads()};
   cv.onkeydown=e=>{
    const dir={ArrowUp:32,ArrowDown:-32,ArrowLeft:-1,ArrowRight:1}[e.key];
    if(!dir&&e.key!=='Escape')return;e.preventDefault();auto=false;vid.pause();
    const base=1024*j;which=e.key==='Escape'?-1:base+fit((which>>10===j?which-base:528)+dir,0,1023);drawPads()
   }
 });
 const nearby=new IntersectionObserver(rows=>{if(rows.some(r=>r.isIntersecting)&&!preload)change(pick.value)},{rootMargin:'550px 0px'});
 nearby.observe(panel);
 const io=new IntersectionObserver(([r])=>{
  show=r.isIntersecting&&r.intersectionRatio>=.18;
  if(show){if(!preload)change(pick.value);resume()}else if(auto||!r.isIntersecting)pause();
 },{threshold:[0,.18]});io.observe(panel);
 document.addEventListener('visibilitychange',()=>document.hidden?pause():resume());
 $('reelsToggle').addEventListener('click',()=>{if(auto&&$('reelsToggle').getAttribute('aria-pressed')!=='true')pause();else resume()});
 if(location.hash==='#streams')change(pick.value)
})();
