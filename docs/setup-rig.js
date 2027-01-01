/* Mounting drawings use saved poses and projected physical anchors. */
'use strict';
(()=>{
const $=id=>document.getElementById(id),stage=$('stage'),cv=$('model'),still=$('poster'),movie=$('fallback');
const words=$('mountWords'),turn=$('turn'),rigScene=$('rigScene'),overlay=$('leaders');
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const scenes=window.sceneTable,models=window.RIG_MODELS;
const choices=[...document.querySelectorAll('#parts button')];
const query=new URLSearchParams(location.search);
const controls=stage.querySelector('.viewControls');
const spec={
 PandaGrip:['손끝 밖에 닿는 힘까지',[
 ['손가락 뿌리 두 곳','안쪽 패드와 손가락 옆면에 걸리는 힘을 함께 읽습니다. 접시를 밀 때도 접촉이 잡힙니다.'],
 ['손목 한 곳','손 전체에 걸린 힘에서 두 손가락의 힘을 뺍니다. 세 힘은 모두 손목 좌표로 맞춘 뒤 계산합니다.'],
 ['안쪽 패드 두 면 · 선택 사항','16 × 16 mm 면에 밀착시킨 가상 광학 센서로 눌린 모양을 봅니다. 집게 간격은 유지합니다.']
 ],'시뮬레이션에서 접촉력만 계산합니다. 색 띠와 격자는 위치를 설명하는 표시입니다.'],
 MicroGrip:['핀을 쥐는 두 면',[
 ['안쪽 패드 두 곳','핀 삽입 환경의 집게에는 22 × 37.5 mm 패드가 달려 있습니다. 각 패드의 충돌 칸 32 × 32개를 그대로 씁니다.'],
 ['세 방향의 힘','각 칸에 걸린 힘을 22 ms마다 뉴턴 단위로 읽습니다. 처음부터 핀을 쥐고 있어 힘이 0에서 시작하지 않습니다.']
 ],'삽입 환경 자체의 패드와 시간을 유지합니다. Panda용 센서로 바꾸지 않습니다.']
};
function setupText(id){
 if(spec[id])return spec[id];
 const pin=id.startsWith('20');
 const cams=id==='Heat'?['가려지는 접시를 보는 두 방향','위쪽 A는 배치, 사선 B는 집게 아래 접시를 봅니다. 고정 구성은 B를 씁니다. 위쪽 카메라는 작업대 밖의 가로대에 달았습니다.']:
  id==='lab'?['시료와 버튼을 함께 보는 배치','위쪽 A로 용기와 거치대의 위치를 보고, 오른쪽 B로 용기의 높이와 버튼 누름을 확인합니다.']:
  pin?['핀과 구멍을 나란히 보는 배치','원래 카메라 A를 유지하고, 집게가 가리는 쪽에 반대 방향 카메라 B를 뒀습니다.']:
  ['원래 시점과 보조 시점','공개 시연의 사선 A를 유지합니다. 보조 카메라 B는 왼쪽 위에서 손과 물체가 겹치는 부분을 봅니다.'];
 return [cams[0],[
 ['외부 카메라 두 대',cams[1]],
 [pin?'집게 카메라와 깊이':'손목 카메라와 깊이',pin?'집게에 붙은 영상과 같은 시점에서 70–500 mm 거리를 읽습니다.':
 '집게 가까이에 있는 물체를 봅니다. 같은 시점에서 '+(id==='Heat'||id==='lab'?'195–2,000':'70–2,000')+' mm의 깊이를 읽습니다.'],
 ['열화상 한 대와 마이크 한 대','위에서 물체 표면의 온도를 보고 작업대 옆에서 접촉음을 받습니다. '+(id==='Heat'||id==='lab'?'온도는 가상 조건으로 정합니다.':'원본 과제에는 목표를 알려 주는 온도 차를 넣지 않습니다.')]
 ],'Blender로 표시한 설치 예시입니다. 시뮬레이터의 가상 카메라와 지지대는 로봇의 움직임을 막지 않습니다.'];
}
let part=['scene','PandaGrip','MicroGrip'].includes(query.get('rig'))?query.get('rig'):(location.hash==='#tour'?'scene':'PandaGrip');
rigScene.value=$('clip').value||'G2';
let engine,loading,changed=0,id,enabled=!reduced.matches,seen=false,pending=false,view='still',yaw=0,tilt=0,scale=1,anchor,drag,raf=0,prior=0;
function info(k){
 const [h,items,blurb]=setupText(k);
 const head=document.createElement('h3');head.textContent=h;
 const dl=document.createElement('dl');
 for(const [label,body] of items){
  const dt=document.createElement('dt'),dd=document.createElement('dd');
  dt.textContent=label;dd.textContent=body;dl.append(dt,dd);
 }
 const note=document.createElement('p');note.textContent=blurb;
 words.replaceChildren(head,dl,note);
 $('drawing').textContent=k==='PandaGrip'?'Panda · 가상 장착도':k==='MicroGrip'?'M3L · 패드 위치':(k==='lab'?'실험대':k.startsWith('20')?'M3L':k)+' · '+models[k].time_s.toFixed(2)+'초 자세';
}
function labels(){
 if(!id||!anchor||view==='video'){overlay.replaceChildren();return}
 const w=stage.clientWidth,h=stage.clientHeight;
 const size=w<385?12:13;
 let marks=[];
 function mark(key,name,left,top){
  const p=anchor[key];
  if(!p||p[0]<0||p[1]<0||p[0]>1||p[1]>1)return;
  const x=p[0]*w,y=p[1]*h,a=left?18:w-18,b=h*top;
  const start=left?'start':'end',sgn=left?1:-1;
  const length=name.length*size*.91;
  const end=a+sgn*length;
  const tip=Math.min(21,Math.max(0,Math.abs(end-x)*.18));
  marks.push('<path d="M'+x+' '+y+' L'+(end+sgn*tip)+' '+(b+6)+' H'+a+'" fill="none" stroke="#f8fbff" stroke-width="3.8"/><path d="M'+x+' '+y+' L'+(end+sgn*tip)+' '+(b+6)+' H'+a+'" fill="none" stroke="#2666d4" stroke-width="1.3"/><circle fill="#125be7" stroke="white" stroke-width="2.4" r="4.7" cx="'+x+'" cy="'+y+'"/><text x="'+a+'" y="'+b+'" style="paint-order:stroke" stroke="#f6faff" stroke-width="4.5" text-anchor="'+start+'" fill="#124ebc" font-size="'+size+'" font-weight="700">'+name+'</text>');
 }
 if(id==='PandaGrip'){
  const left=anchor.rootLeft[0]<anchor.rootRight[0]?'Left':'Right';
  const right=left==='Left'?'Right':'Left';
  mark('wrist','손목',false,.16);mark('root'+left,'손가락 뿌리',true,.44);mark('face'+right,'안쪽 패드',false,.74);
 }else if(id==='MicroGrip'){
  mark('left','왼쪽 패드',anchor.left[0]<anchor.right[0],.58);
  mark('right','오른쪽 패드',anchor.right[0]<=anchor.left[0],.58);
 }else{
  mark('A','외부 A',true,.25);mark('B','외부 B',false,.34);
  mark('ir','열화상',false,.14);mark('mic','마이크',true,.76);
  mark('wrist',id.startsWith('20')?'집게':'손목',false,.64);
 }
 overlay.innerHTML=marks.join('');
}
function fallbackAnchors(){
 if(!id||!still.naturalWidth||!id.endsWith('Grip')){anchor=null;labels();return}
 const w=stage.clientWidth,h=stage.clientHeight;
 const s=Math.min(w/still.naturalWidth,h/still.naturalHeight);
 const rx=s*still.naturalWidth/w,ry=s*still.naturalHeight/h;
 anchor=Object.fromEntries(Object.entries(models[id].overview).map(([k,[x,y]])=>[k,[.5+(x-.5)*rx,.5+(y-.5)*ry]]));labels();
}
function draw(){
 if(view==='still'){fallbackAnchors();return}
 if(view!=='model'||!engine)return;
 anchor=engine.draw(0,yaw,tilt,scale);labels();
 cv.dataset.angle=yaw.toFixed(3);
}
function animate(t){
 raf=0;
 if(!enabled||view!=='model'||!seen||document.hidden)return;
 if(!prior||t-prior>=1000/25){
  if(prior)yaw=(yaw+Math.min(t-prior,100)*.013)%360;
  prior=t;draw();
 }
 raf=requestAnimationFrame(animate);
}
function sync(){
 if(raf)cancelAnimationFrame(raf);raf=0;prior=0;
 const rotate=enabled&&seen&&!document.hidden;
 turn.textContent=enabled?'회전 멈춤':'자동 회전';
 turn.setAttribute('aria-pressed',String(enabled));
 if(rotate&&view==='model')raf=requestAnimationFrame(animate);
 if(rotate&&view==='video')movie.play().catch(()=>{});else movie.pause();
}
function setView(state){
 view=state;cv.hidden=state!=='model';still.hidden=state!=='still';movie.hidden=state!=='video';
 controls.hidden=state==='still';for(const x of ['home','out','in'])$(x).hidden=state!=='model';
 stage.dataset.view=state;
 draw();sync();
}
function loadEngine(){
 if(!loading)loading=new Promise((resolve,reject)=>{
  const s=document.createElement('script');
  s.src='rig-engine.js?v=3';s.onload=resolve;s.onerror=reject;document.head.append(s);
 });
 return loading;
}
function defaults(){
 const palm=id==='PandaGrip',m=id==='MicroGrip';
 yaw=palm?34:m?-13:0;tilt=palm?-46:m?-36:0;
 scale=stage.clientWidth<400?(palm?1.14:m?1.12:1.05):(palm?1.22:m?1.20:1.10);
}
function fallback(){
 if(!id)return;
 if(['G2','Heat','lab','20101'].includes(id)){
  movie.src='media/turntables/'+id+'.mp4?v=3';setView('video');
 }else setView('still');
}
async function showPart(next){
 part=next;
 id=part==='scene'?rigScene.value:part;
 const version=++changed;
 info(id);defaults();
 $('mountChooser').hidden=part!=='scene';
 for(const b of choices)b.setAttribute('aria-pressed',String(b.dataset.part===part));
 stage.dataset.drawing=id;
 still.onload=fallbackAnchors;still.alt=$('drawing').textContent;
 still.src=(id==='lab'?'figures/rig-main.webp':'figures/models/'+id+'.webp')+'?v=3';
 anchor=null;overlay.replaceChildren();setView('still');
 pending=!seen;if(pending)return;
 try{
  await loadEngine();if(version!==changed)return;
  if(!engine)engine=window.createInstrument(cv);
  await engine.change(id,models[id]);
  if(version!==changed)return;
  setView('model');
 }catch(e){
  if(version===changed)fallback();
 }
}
cv.addEventListener('webglcontextlost',e=>{e.preventDefault();fallback()});
cv.addEventListener('webglcontextrestored',()=>{engine=null;showPart(part)});
function adjust(a,b){
 enabled=false;sync();yaw=a;tilt=Math.max(part==='scene'?-23:-84,Math.min(59,b));draw();
}
turn.onclick=()=>{enabled=!enabled;sync()};
$('home').onclick=()=>{enabled=false;defaults();sync();draw()};
$('in').onclick=()=>{scale=Math.min(2.25,scale+.16);draw()};
$('out').onclick=()=>{scale=Math.max(.67,scale-.16);draw()};
cv.onpointerdown=e=>{
 if(e.button!==0||view!=='model')return;
 cv.setPointerCapture(e.pointerId);drag={id:e.pointerId,x:e.clientX,y:e.clientY,a:yaw,b:tilt};
};
cv.onpointermove=e=>{
 if(drag&&e.pointerId===drag.id&&Math.abs(e.clientX-drag.x)+Math.abs(e.clientY-drag.y)>2)adjust(drag.a-(e.clientX-drag.x)*.49,drag.b+(e.clientY-drag.y)*.28);
};
cv.onlostpointercapture=cv.onpointercancel=cv.onpointerup=()=>{drag=null};
cv.onkeydown=e=>{
 const key=e.key;
 if(key==='ArrowLeft')adjust(yaw-15,tilt);else if(key==='ArrowRight')adjust(yaw+15,tilt);
 else if(key==='ArrowUp')adjust(yaw,tilt+6);else if(key==='ArrowDown')adjust(yaw,tilt-6);
 else if(key==='Home')$('home').click();else if(key===' ')turn.click();else return;
 e.preventDefault();
};
for(const b of choices)b.onclick=()=>showPart(b.dataset.part);
rigScene.onchange=()=>showPart('scene');
window.addEventListener('clipchange',event=>{
 if(!Object.hasOwn(scenes,event.detail))return;
 rigScene.value=event.detail;if(part==='scene')showPart('scene');
});
document.addEventListener('visibilitychange',sync);
reduced.addEventListener?.('change',e=>{if(e.matches){enabled=false;sync()}});
new ResizeObserver(draw).observe(stage);
const observer=new IntersectionObserver(entries=>{
 seen=entries[0].isIntersecting;
 if(seen&&pending){showPart(part)}
 else sync();
},{rootMargin:'170px 0px'});
showPart(part);observer.observe(stage);
})();
