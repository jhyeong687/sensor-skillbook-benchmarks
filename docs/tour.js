'use strict';
(()=>{
 const sec=$('tour'),stage=$('tourStage'),canvas=$('tourCanvas'),sel=$('tourSelect'),tip=$('tourLabel'),nav=sec.querySelector('.tourNav');
 const names=Object.fromEntries(PANEL.tasks.map(r=>[r.code,r.label_ko]));
 Object.assign(names,{lab:'화학 실험대',Heat:'온도만 바꾼 그릇',20101:'삽입 · 시연 B',20100:'삽입 · 시연 A',20102:'삽입 · 시연 C'});
 let code='G2',obj,engine=null,visible=false,ready=false,loading=false,serial=0,script=null;
 const low=matchMedia('(prefers-reduced-motion: reduce)');
 let spin=!low.matches,stageVisible=false,spinning=0,last=0,rest=0,priorY=scrollY,progress=0,phase=-1,yaw=0,tilt=0,zoom=1,schedule=0,drag=null;
 const loops=$$('.spinGallery button'),visibleLoops=new Set();
 const views=['전체','열화상','마이크','손목','촉각'];
 const axes=['B','ir','mic','wrist','pads'];
 const labels={A:'외부 A',B:'외부 B',ir:'열화상',mic:'마이크',wrist:'손목 RGB·깊이',pads:'손끝 패드'};
 const signal=['#145bde','#b7530c','#6740ce','#007975','#134fd3'];
 const text=(id,t)=>$(id).textContent=t;
 function addOption(id){
  if(RIG_MODELS[id])sel.add(new Option((names[id]||id)+(id.length===2?' · '+id:''),id));
 }
 ['L2','O1','G1','S1','S2','O2','G2','G3','G4','K1','K2','L1','T1','T2','T3','Heat','20101','20100','20102','lab'].forEach(addOption);
 function copy(k){
  const lab=code==='lab',heat=code==='Heat',ins=code.startsWith('20'),stock=!(lab||heat||ins);
  const t=[
   ['외부 RGB 2대','한쪽에서 가린 물체를 다시 보려면',
    stock?'외부 A는 공개 시연의 원래 시점이다. 보조 B는 가려진 물체를 찾아볼 수 있도록 왼쪽 위에 두었다. 두 영상을 항상 받을지, 가려졌을 때만 B를 요청할지를 비교한다.':
    ins?'삽입 환경의 원래 64 × 64 영상을 A로 쓴다. 반대편에 B를 두고 한쪽 손가락이 핀이나 구멍을 가리는 순간을 확인한다.':
    lab?'위에서 내려다보는 A로 두 시료를 구별한다. 오른쪽의 B는 같은 높이처럼 보이는 용기와 받침 사이의 간격을 옆에서 관찰한다.':
    '세 그릇이 겹쳐 보이지 않도록 A를 위에 두고, 사선에 B를 두었다. 위치와 색은 같게 유지하고 가상의 온도 분포만 따로 바꾼다.',
    stock?'별도 시연 60개의 660개 시점에서 B가 목표를 놓친 횟수는 정면 98회, 왼쪽 위 7회였다.':
    ins?'추가 B는 128 × 128이다. 후보 선택과 별개인 72개 자세 모두에서 핀과 홈이 보였다.':
    lab?'위에서 본 시료 위치 오차는 약 1.51 mm였다. 양쪽 어깨 시점에서는 각각 9 mm를 넘었다.':'보조 B는 앞쪽 사선이다. 열 센서의 위치는 두 영상의 시점과 다르다.'],
   ['열화상 1대 · 32 × 24','같은 색의 물체가 다르게 보이는 순간',
    lab?'집기 전에는 실온에 가까운 용기를 고른다. 누른 뒤에는 용기 벽의 온도 변화를 기다린다. 카메라가 읽는 것은 표면의 모의 온도다.':
    heat?'세 그릇이 한 화면에 들어오는 위쪽에 고정했다. 온도를 바꿔도 RGB 장면은 같아서, 위치 기억과 온도에 따른 선택을 구분할 수 있다.':
    '위에서 작업 영역을 내려다본다. 여기서는 배경과 집게의 온도만 가정한다. 정답 물체를 뜨겁게 표시하지 않아 불필요한 관측 요청도 셀 수 있다.',
    '초당 4개의 전체 열 영상을 만든다. 두 부분을 번갈아 읽으므로 한 화면에도 서로 다른 시각의 값이 섞인다.'],
   ['단일 마이크 · 48 kHz','화면이 가려져도 소리가 날까?',
    lab?'누름 장치 옆에 마이크를 두고 스위치가 눌리는 소리와 물체 접촉음을 합성한다. 빈 받침에서도 소리가 나기 때문에 소리만으로 주입 성공을 알 수 없다.':
    '작업대 옆에 고정한 마이크 한 개로 접촉 세기 변화에 따른 합성음을 기록한다. 별도의 방향 추정 없이 충돌 시점이 다음 관측을 요청할 단서가 되는지 본다.',
    '요청 직전 0.25초의 모노 파형을 준다. 거리 감쇠와 전달 지연을 적용하며 실제 녹음과는 차이가 있다.'],
   ['손목 RGB 1대 · 같은 시점의 깊이','가까이 가면 깊이가 보일까?',
    ins?'집게와 함께 움직이는 보조 카메라를 달았다. 핀 끝과 구멍의 상대 위치를 내려다보고 같은 광축에서 거리를 읽는다.':
    '외부에서 가려지는 손끝을 따라가기 위해 손목 영상을 쓴다. 같은 시점의 깊이 영상은 픽셀마다 손목에서 얼마나 떨어져 있는지를 보여 준다.',
    stock?'접촉 시 목표의 유효 깊이가 남은 시연은 최소 거리 195 mm에서 5/60개, 70 mm에서 60/60개였다. 이상적인 깊이에 거리 제한만 적용한 결과다.':ins?'유효 거리는 70~500 mm다. 시뮬레이터에서 계산한 깊이에 거리 제한을 적용했다.':'195 mm보다 가까운 곳은 무효로 둔다. 이때는 손목 영상과 촉각을 함께 살펴본다.'],
   ['양쪽 손끝 · 패드 2개','어디에 닿았고, 얼마나 눌렸을까?',
    ins?'각 패드의 32×32개 충돌 칸에서 힘을 읽어 가까운 77개 측정점 중 세 점에 나눈다. 원본 각도 지도도 비교할 수 있다.':
    '손가락 안쪽의 16 × 16 mm 패드에서 접촉 위치와 힘을 읽는다. 손가락 옆면으로 물체를 밀면 동작은 진행돼도 패드 값이 0일 수 있다.',
    ins?'조작 주기는 22 ms다. 손잡이를 계속 잡고 있으므로 시작부터 힘이 걸리며 변화량과 절댓값을 구분해야 한다.':'초당 100회, 패드마다 77점에 전단 두 축과 압축 한 축을 기록한다. 점 크기는 힘을 읽기 위한 표시다.']
  ][k];
  for(const [j,id] of ['tourType','tourTitle','tourReason','tourInfo'].entries())text(id,t[j]);
  nav.querySelectorAll('button').forEach((b,i)=>b.setAttribute('aria-pressed',i===k?'true':'false'));
  tip.querySelector('span').textContent=labels[axes[k]];tip.style.setProperty('--signal',signal[k]);
 }
 function draw(){
  schedule=0;
  if(!obj)return;
  const idx=Math.max(0,Math.min(4,Math.round(progress*4)));
  if(phase!==idx){phase=idx;copy(idx)}
  if(ready)canvas.dataset.orbit=yaw.toFixed(3);
  const points=ready?engine.draw(progress,yaw,tilt,zoom):obj.overview;
  $('tourBar').style.width=(progress*100).toFixed(2)+'%';
  if(!points||!points[axes[idx]]){tip.hidden=true;return}
  let [x,y]=points[axes[idx]];
  if(!ready){
   let w=stage.clientWidth,h=stage.clientHeight,ar=code==='lab'?1/.74:1.6;
   let dw=Math.min(w,h*ar),dh=dw/ar;
   x=.5+(x-.5)*dw/w;y=.5+(y-.5)*dh/h
  }
  tip.hidden=!(x>.035&&x<.965&&y>.09&&y<.96);
  tip.style.left=100*x+'%';tip.style.top=100*y+'%';tip.classList.toggle('oppo',x>.66)
 }
 function update(){if(!schedule)schedule=requestAnimationFrame(draw)}
 function near(){
  const q=stage.getBoundingClientRect();
  return q.top<innerHeight+560&&q.bottom>-560
 }
 function position(){
  const rect=stage.getBoundingClientRect();
  const inView=rect.top<innerHeight+90&&rect.bottom>-90;
  if(inView!==stageVisible){stageVisible=inView;animate()}
  if(near()&&!ready&&!loading){visible=true;load()}
  if(spin&&stageVisible&&!low.matches&&!drag&&!sec.classList.contains('tourLarge')&&performance.now()>rest){
   const dy=scrollY-priorY;
   if(Math.abs(dy)<innerHeight*.7){yaw=(yaw+dy*.045)%360;update()}
  }
  priorY=scrollY
 }
 function choose(k){
  yaw=tilt=0;zoom=1;progress=k/4;rest=performance.now()+2800;update()
 }
 function cycle(now){
  spinning=0;
  if(!spin||!stageVisible||document.hidden||!ready)return;
  const delta=last?Math.min(130,now-last):0;
  if(!last||now-last>=1000/25){
   if(!drag&&now>rest){yaw=(yaw+delta*.012)%360;draw()}
   last=now;
  }
  spinning=requestAnimationFrame(cycle)
 }
 function animate(){
  const on=spin&&!document.hidden;
  for(const b of loops){
   const v=b.querySelector('video');
   if(on&&visibleLoops.has(b)&&!sec.classList.contains('tourLarge')){
    if(!v.getAttribute('src')){v.muted=true;v.src=v.dataset.path}
    if(v.paused)v.play().catch(()=>{})
   }else if(!v.paused)v.pause()
  }
  if(!on||!stageVisible||!ready){
   if(spinning)cancelAnimationFrame(spinning);spinning=0;last=0;
  }else if(!spinning)spinning=requestAnimationFrame(cycle)
 }
 function controls(){
   $('tourMode').textContent=spin?'회전 멈춤':'자동 회전';
   $('spinMode').textContent=spin?'Ⅱ  전체 회전 멈춤':'▶  전체 자동 회전';
   for(const b of [$('tourMode'),$('spinMode')])b.setAttribute('aria-pressed',String(spin));
   if(ready)text('tourHint',spin?'자동 회전 중 · 드래그하거나 방향키로 각도를 바꿀 수 있습니다.':'드래그하거나 방향키로 각도를 바꿀 수 있습니다.');
   animate()
 }
 function useEngine(){
  if(window.createInstrument)return Promise.resolve();
  return script??=new Promise((ok,no)=>{const n=document.createElement('script');n.onload=ok;n.onerror=no;n.src='rig-engine.js';document.head.appendChild(n)})
 }
 async function load(){
  if((!visible&&!near())||!obj||ready||loading||stage.dataset.failed===code)return;loading=true;const loadId=++serial;
  text('tourBadge','3D 불러오는 중');
  try{
   await useEngine();if(loadId!==serial)return;
   if(!engine)engine=window.createInstrument(canvas);
   await engine.change(code,obj);
   if(loadId!==serial)return;
   loading=false;ready=true;draw();stage.classList.add('live');text('tourBadge','3D · '+(code==='Heat'?'열 대조':code==='lab'?'실험대':code));
   controls();
  }catch(err){
   if(loadId!==serial)return;
   stage.dataset.failed=code;console.warn('Viewer fallback',err.message);
   loading=false;ready=false;stage.classList.remove('live');text('tourBadge','정지 배치도');
   text('tourHint','센서 이름을 누르면 정지 배치도에서 위치를 볼 수 있어요.');update();
  }
 }
 function change(){
  ++serial;code=sel.value;progress=0;rest=0;
  $('tourFeel').href='?scene='+code+'&contact=1#streams';
  for(const card of loops)card.setAttribute('aria-pressed',String(card.dataset.scene===code));
  obj=RIG_MODELS[code];phase=-1;ready=false;loading=false;yaw=tilt=0;zoom=1;
  delete stage.dataset.failed;stage.classList.remove('live');
  const lab=code==='lab',heat=code==='Heat',insert=code.startsWith('20');
  $('tourPoster').src=lab?'figures/rig-main.webp':'figures/models/'+code+'.webp';
  $('tourPoster').alt=names[code]+' 센서 위치 설명도';
  $('tourStill').src=lab?'figures/rig-reverse.webp':'figures/models/'+code+'-close.webp';
  $('tourStill').alt=names[code]+(lab?' 배치도 반대편 모습':' 손끝 확대');
  text('tourStillCap',names[code]+' · '+(lab?'반대편에서 본 장비':'손끝 확대')+' · '+obj.time_s.toFixed(3)+'초');
  text('tourFrame',obj.time_s.toFixed(3)+' s');
  text('tourBadge','배치도');
  text('tourSpecific',insert?'이 장면은 M3L 연구에서 쓰인 공개 삽입 환경이다. 집게는 처음부터 핀을 쥐고 있다. 외부 A와 원래 촉각을 유지하고 다른 다섯 입력을 연결했다.':
   lab?'실험대도 같은 방식으로 만들었다. 센서 막대와 렌즈 하우징은 설명용이다. 패드 표시는 양손의 대략적인 중간 지점이다.':
   heat?'온도만 바꾼 그릇 실험에서는 A를 위에, B를 정면 사선에 고정했다. 원래 위치를 지정하는 지시는 여기서 따뜻한 그릇을 고르라는 지시로 바뀐다.':
   '이 배치도는 보조 B를 왼쪽 위에 둔 설정이다. 공개 시연 원본과 센서 비교용으로 저장한 영상은 추가 시점과 구분해 표기했다. 이 장면은 공개 동작 0번에서 골랐다.');
  const xyz={...obj.xyz};if(obj.pads){delete xyz.pads;xyz['왼쪽 패드']=obj.pads[0];xyz['오른쪽 패드']=obj.pads[1]}
  $('tourCoords').innerHTML=Object.entries(xyz).map(([k,v])=>'<tr><th>'+ (labels[k]||k)+'</th>'+v.map(z=>'<td>'+Number(z.toFixed(4))+'</td>').join('')+'</tr>').join('');
  const a=$('tourLink');a.href=lab?'#assay':heat?'#heat':insert?'touch.html?clip='+code:'tasks.html?case='+code;
  a.textContent=(insert?'삽입 기록 보기':lab?'실험대 보기':heat?'온도 대조 보기':'원본 시연 보기')+' ↗';
  animate();update();load();
 }
 for(let i=0;i<5;i++){
  const b=document.createElement('button');b.type='button';b.textContent=views[i];b.onclick=()=>choose(i);nav.appendChild(b)
 }
 const query=new URLSearchParams(location.search).get('scene');
 sel.value=Object.prototype.hasOwnProperty.call(RIG_MODELS,query)?query:'G2';
 sel.onchange=change;
 $('spinMode').onclick=$('tourMode').onclick=()=>{spin=!spin;rest=0;position();controls()};
 $('tourReset').onclick=()=>{yaw=tilt=0;zoom=1;rest=performance.now()+2200;update()};
 const preview=new IntersectionObserver(rows=>{
  for(const r of rows)if(r.isIntersecting)visibleLoops.add(r.target);else visibleLoops.delete(r.target);animate()
 },{threshold:0});
 for(const card of loops){
  preview.observe(card);
  card.onclick=()=>{sel.value=card.dataset.scene;change()}
 }
 new IntersectionObserver(position,{rootMargin:'90px'}).observe(stage);
 document.addEventListener('visibilitychange',animate);
 function large(state){
  sec.classList.toggle('tourLarge',state);animate();
  document.documentElement.style.overflow=state?'hidden':'';
  $('tourExpand').textContent=state?'×':'⛶';$('tourExpand').setAttribute('aria-label',state?'크게 보기 닫기':'배치도 크게 보기');
  if(state)canvas.focus({preventScroll:true});else $('tourExpand').focus({preventScroll:true});
  update()
 }
 $('tourExpand').onclick=()=>large(!sec.classList.contains('tourLarge'));
 addEventListener('keydown',e=>{if(e.key==='Escape'&&sec.classList.contains('tourLarge'))large(false)});
 canvas.onpointerdown=e=>{if(!ready||e.button!==0)return;canvas.setPointerCapture(e.pointerId);drag={x:e.clientX,y:e.clientY,yaw,tilt}};
 canvas.onpointermove=e=>{if(!drag||!ready)return;yaw=drag.yaw-(e.clientX-drag.x)*.45;tilt=fit(drag.tilt+(e.clientY-drag.y)*.27,-44,54);update()};
 canvas.onlostpointercapture=canvas.onpointercancel=canvas.onpointerup=()=>{drag=null;rest=performance.now()+3000};
 canvas.onkeydown=e=>{if(!ready)return;if(e.key==='ArrowLeft')yaw-=15;else if(e.key==='ArrowRight')yaw+=15;else if(e.key==='ArrowDown')tilt-=6;else if(e.key==='ArrowUp')tilt+=6;else if(e.key==='Home')yaw=tilt=0;else return;e.preventDefault();rest=performance.now()+3000;update()};
 canvas.addEventListener('webglcontextlost',ev=>{ev.preventDefault();loading=false;ready=false;stage.classList.remove('live');text('tourBadge','정지 배치도');update()});
 canvas.addEventListener('webglcontextrestored',()=>{load()});
 const onHeight=()=>{position();update()};
 addEventListener('scroll',position,{passive:true});addEventListener('resize',onHeight);new ResizeObserver(onHeight).observe(stage);
 new IntersectionObserver(items=>{visible=items[0].isIntersecting;if(visible){position();load()}},{rootMargin:'420px'}).observe(sec);
 low.addEventListener('change',()=>{spin=!low.matches;controls()});
 change();controls();
 addEventListener("load",position);addEventListener("pageshow",position);requestAnimationFrame(position);
})();
