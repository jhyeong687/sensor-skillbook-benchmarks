/* Saved simulation records only. No external scripts, cookies, or simulator calls. */
'use strict';
(()=>{
const $=id=>document.getElementById(id);
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const query=new URLSearchParams(location.search);
const table=[
 ['O1','수프 캔을 바구니에 넣기','같은 명령을 내려도 둥근 캔의 충돌 형상에 따라 양쪽 패드의 힘이 달라집니다.'],
 ['O2','크림치즈 상자를 바구니에 넣기','보정 형상에서는 패드가 상자를 잡지 못하고 서로 맞닿습니다. 원본 형상과 비교해 보세요.'],
 ['G1','가운데 서랍 열기','손잡이를 당길 때 손끝 패드가 닿지 않아도 손가락 옆면에는 힘이 걸립니다.'],
 ['G2','접시를 스토브 앞으로 밀기','손가락 몸체로 접시를 미는 동안 손끝 패드에는 힘이 걸리지 않습니다.'],
 ['G3','스토브 켜기','스위치를 미는 짧은 순간에 손가락에 걸리는 힘의 방향을 볼 수 있습니다.'],
 ['G4','와인병을 랙에 놓기','병을 잡고 놓을 때 손가락의 힘과 접촉 위치가 어떻게 바뀌는지 살펴보세요.'],
 ['S1','탁자 중앙의 검은 그릇 옮기기','탁자 위에 드러난 그릇을 집습니다. 위 서랍 속 그릇과 손목 시야를 비교해 보세요.'],
 ['S2','위 서랍 속 검은 그릇 옮기기','서랍이 그릇을 가릴 때 두 외부 카메라와 손목 시야를 비교해 보세요.'],
 ['K1','전자레인지 열기','손바닥 쪽에 문이 닿으면 손끝 패드만으로는 힘을 읽기 어렵습니다.'],
 ['K2','책을 정리함 앞칸에 넣기','책을 들 때와 놓을 때 손끝에 걸리는 힘의 방향이 어떻게 달라지는지 살펴보세요.'],
 ['L1','스토브를 켜고 모카포트 올리기','스위치를 누르는 순간과 모카포트를 잡는 순간에 힘이 걸리는 부위가 다릅니다.'],
 ['L2','아래 서랍에 그릇을 넣고 닫기','그릇을 집고 서랍을 닫습니다. 손끝과 손가락 몸체의 역할이 달라집니다.'],
 ['T1','앞 그릇을 접시에 놓기','세 그릇 중 앞에 있는 그릇을 옮깁니다. 지시문과 위치만으로 결정하는 대조 과제입니다.'],
 ['T2','가운데 그릇을 접시에 놓기','세 그릇 중 가운데 그릇을 옮깁니다. 온도 단서는 주지 않습니다.'],
 ['T3','뒤 그릇을 접시에 놓기','세 그릇 중 뒤에 있는 그릇을 옮깁니다. 온도 단서는 주지 않습니다.'],
 ['Heat','따뜻한 그릇 고르기','그릇을 집을 때 양쪽 패드에 힘이 걸립니다. ‘짧은 접촉 보기’로 두 영상 사이에 생긴 힘을 확인해 보세요.'],
 ['20100','핀 끼우기 · A','이미 핀을 쥔 채 시작합니다. 양쪽 패드의 좁은 접촉 띠와 힘의 방향을 보세요.'],
 ['20101','핀 끼우기 · B','이미 핀을 쥔 채 시작합니다. 좁은 접촉 띠의 점을 짚으면 세 축의 힘을 읽을 수 있습니다.'],
 ['20102','핀 끼우기 · C','이미 핀을 쥔 채 시작합니다. 핀이 움직일 때 그리퍼의 양쪽 힘을 비교해 보세요.'],
 ['lab','시료 측정과 버튼 누르기','시료를 옮기고 버튼을 누릅니다. 용기의 온도 변화와 누를 때의 합성음을 확인해 보세요.']
];
const byCode=Object.fromEntries(table.map(a=>[a[0],a]));
const pin=k=>k.startsWith('20');
const ext=k=>k==='Heat'||k==='lab';
const known=k=>Object.hasOwn(byCode,k);
const group=k=>pin(k)?'M3L':k==='lab'?'가상 실험대':k==='Heat'?'온도 대조':(k.startsWith('T')?'LIBERO · 위치 대조':'LIBERO · 대표 과제');
function addChoices(sel){
 let prior,scope;
 for(const [code,title] of table){
  const g=group(code);
  if(g!==prior){scope=document.createElement('optgroup');scope.label=g;sel.append(scope);prior=g}
  const label=ext(code)?title:pin(code)?'M3L · '+title:code+' · '+title;
  scope.append(new Option(label,code));
 }
}
addChoices($('clip'));
addChoices($('rigScene'));
window.sceneTable=byCode;
let rotations=!reduced.matches;
const reels=Array.from(document.querySelectorAll('[data-film]'));
const reelToggle=$('reelPause');
function reelState(){
 reelToggle.textContent=rotations?'회전 멈추기':'자동 회전';
 for(const v of reels){
  if(rotations&&v.dataset.visible==='yes'&&!document.hidden){
   if(!v.src)v.src='media/turntables/'+v.dataset.film+'.mp4?v=4';
   v.muted=true;v.play().catch(()=>{});
  }else v.pause();
 }
}
const reelsIn=new IntersectionObserver(entries=>{
 for(const e of entries)e.target.dataset.visible=e.isIntersecting?'yes':'no';
 reelState();
},{rootMargin:'70px 0px'});
for(const v of reels){v.autoplay=false;reelsIn.observe(v)}
reelToggle.onclick=()=>{rotations=!rotations;reelState()};
reelState();

const clip=$('clip'),vid=$('video'),seek=$('seek'),quad=$('quad'),dots=$('dots');
const ctx=$('temp').getContext('2d'),sound=$('wave').getContext('2d'),planes=$('pads');
const clamp=(v,lo,hi)=>Math.max(lo,Math.min(hi,v));
const pretty=(x,p=2)=>(Math.abs(x)<.5*10**(-p)?0:x).toFixed(p).replace('-','−');
const bytes=str=>Uint8Array.from(atob(str),x=>x.charCodeAt(0));
const triplet=(a,start)=>a.subarray(start,start+3);
const sign=(n,p=2)=>(n>.5*10**(-p)?'+':'')+pretty(n,p);
const norm=v=>Math.hypot(...v);
const node=(tag,cl,txt)=>{const el=document.createElement(tag);if(cl)el.className=cl;if(txt!=null)el.textContent=txt;return el};
const tasks=new Map();
let file,frame=-1,token=0,wanted=0,near=false,ready=false,auto=!reduced.matches,visible=true;
let preventPlay=false;
window.sensorClip=async(key,blob)=>{
 const task=tasks.get(key);if(!task)return;
 try{
  const stream=new Blob([bytes(blob)]).stream().pipeThrough(new DecompressionStream('gzip'));
  const d=JSON.parse(await new Response(stream).text());
  if((d.geometry==='stock'?'stock_':'')+d.code!==key||d.circles.length!==d.n)throw Error('기록 길이 불일치');
  d.heat=new Int16Array(bytes(d.heat).buffer);d.wave=new Int16Array(bytes(d.wave).buffer);
  if(d.heat.length!==768*d.n||d.wave.length!==2*Math.round((d.n-1)*d.dt*1000))throw Error('신호 길이 불일치');
  d.last=(d.n-1)*d.stride;const s=d.points;
  s.ids=bytes(s.ids);s.xyz=new Float32Array(bytes(s.xyz).buffer);
  d.region=d.region?bytes(d.region):null;
  if(s.offsets.length!==d.last+2||s.ids.length!==s.offsets.at(-1)||s.xyz.length!==3*s.ids.length||
     s.positions.length!==77||d.stride!==(pin(d.code)?1:5)||d.region&&d.region.length!==4*(d.last+1))throw Error('촉각 시각 불일치');
  d.net=[new Float64Array(d.last+1),new Float64Array(d.last+1)];
  for(let i=0;i<=d.last;i++){
   const sum=[[0,0,0],[0,0,0]];
   for(let j=s.offsets[i];j<s.offsets[i+1];j++){
    const side=s.ids[j]<77?0:1;
    for(let k=0;k<3;k++)sum[side][k]+=s.xyz[3*j+k];
   }
   for(let k=0;k<2;k++)d.net[k][i]=norm(sum[k]);
  }
  task.resolve(d);
 }catch(e){task.reject(e)}
};
function dataFor(name){
 if(tasks.has(name))return tasks.get(name).promise;
 const s=document.createElement('script');
 let resolve,reject;
 const promise=new Promise((yes,no)=>{resolve=yes;reject=no});
 tasks.set(name,{promise,resolve,reject});s.src='data/readouts/'+name+'.js?v=4';
 s.onerror=()=>{tasks.delete(name);s.remove();reject(Error('기록 파일을 열 수 없습니다.'))};
 s.onload=()=>s.remove();document.head.append(s);
 return promise;
}
const therm=[[16,28,79],[75,62,143],[178,67,129],[237,122,73],[255,222,106],[255,255,221]];
function ramp(colors,t){
 const z=clamp(t,0,1)*(colors.length-1),j=Math.min(colors.length-2,Math.floor(z));
 return colors[j].map((v,k)=>Math.round(v+(colors[j+1][k]-v)*(z-j)));
}

const temperatures=Array.from({length:241},(_,i)=>ramp(therm,i/240));
const thermalImg=ctx.createImageData(32,24);
function otherSignals(i){
 let max=-Infinity;
 for(let j=0;j<768;j++){
  const v=file.heat[i*768+j];max=Math.max(v,max);
  const col=temperatures[clamp(v-140,0,240)];
  thermalImg.data.set(col,j*4);thermalImg.data[j*4+3]=255;
 }
 ctx.putImageData(thermalImg,0,0);
 $('peak').textContent='최고 '+(max/10).toFixed(1)+'°C';
 $('temp').title='가상 표면 온도 · 두 부분 화면의 기록 시점 '+file.heatTimes[i].map(t=>(t/1000).toFixed(3)+'초').join(' / ');
 const w=sound.canvas.width,h=sound.canvas.height;
 sound.clearRect(0,0,w,h);sound.strokeStyle='#d5e0f2';sound.lineWidth=2;sound.beginPath();
 for(let j=1;j<5;j++){sound.moveTo(w*j/5,0);sound.lineTo(w*j/5,h)}
 sound.moveTo(0,h/2);sound.lineTo(w,h/2);sound.stroke();
 const end=Math.round(i*file.dt*1000);
 const y=v=>h*(.5-.455*Math.asinh(v/2100)/Math.asinh(32768/2100));
 sound.lineWidth=2.6;sound.strokeStyle='#1859df';sound.beginPath();
 for(let j=Math.max(0,end-250);j<end;j++){
  const x=(j-end+250+.5)*w/250;
  sound.moveTo(x,y(file.wave[2*j]));sound.lineTo(x,y(file.wave[2*j+1]));
 }
 sound.stroke();
}
function markers(){
 const c=dots.getContext('2d'),w=dots.width/2,h=dots.height/2;
 c.clearRect(0,0,2*w,2*h);
 dots.dataset.markers='0';
 if(!file||frame<0||!$('markers').checked||vid.seeking||!ready||sample!==frame*file.stride)return;
 const colors=['#2d7eff','#ff9e41','#b0b8cc','#b0b8cc','#b0b8cc'];
 let shown=0;
 for(let k=0;k<3;k++){
  const X=k===1?w:0,Y=k===2?h:0;
  c.save();c.beginPath();c.rect(X,Y,w,h);c.clip();
  for(const [kind,...v] of file.circles[frame]){
   if(!v[k])continue;
   const x=X+v[k][0]*w,y=Y+v[k][1]*h;
   c.beginPath();c.arc(x,y,10,0,2*Math.PI);c.lineWidth=9;c.strokeStyle='#113461a0';c.stroke();
   c.lineWidth=6;c.strokeStyle='#fff';c.stroke();c.lineWidth=3.7;c.strokeStyle=colors[kind]||'#39bce8';c.stroke();shown++;
  }
  c.restore()
 }
 dots.dataset.markers=String(shown);
}
function arrow(c,x,y,dx,dy,width=4,head=9,color='#10355a'){
 const len=Math.hypot(dx,dy);
 if(len<1.7)return;
 const a=Math.atan2(dy,dx),tip=Math.min(head,.52*len);
 c.save();c.translate(x,y);c.rotate(a);c.lineCap='round';c.lineJoin='round';
 function path(){c.beginPath();c.moveTo(0,0);c.lineTo(len,0);c.moveTo(len-tip,.63*tip);c.lineTo(len,0);c.lineTo(len-tip,-.63*tip)}
 c.strokeStyle='rgba(4,19,41,.92)';c.lineWidth=width+3;path();c.stroke();c.strokeStyle=color;c.lineWidth=width;path();c.stroke();c.restore();
}
let selected=null,tilted=false,sample=-1,requested=null,refs=[],payload=new Float32Array(462),lines=[];
let videoId=null,rafId=null,traceId=null,preGeo='fitted',pulseIndex=0;
const sideName=['왼쪽','오른쪽'],signColors=['#1765ed','#db731b'];
const valueAt=id=>triplet(payload,3*id);
const coord=(id,screen=false)=>{
 const [u,v]=file.points.positions[id%77];
 const pinPad=pin(file.code);
 const x=u*(pinPad?11:8),y=v*(pinPad?18.75:8);
 return screen?project(x,y):[x,y];
};
function project(x,y,z=0,vec=false){
 const k=pin(file.code)?8.25:18.65;
 const a=tilted?-.56:0,b=tilted?.42:0;
 const X=x*Math.cos(a)+z*Math.sin(a);
 const Z=z*Math.cos(a)-x*Math.sin(a);
 const Y=-y*Math.cos(b)+Z*Math.sin(b);
 return [(vec?0:230)+k*X,(vec?0:201)+k*Y];
}
const faceScale=[.0,.125,.25,.375,.5,.625,.75,.875,1];
const spectrum=[[135,104,255],[101,143,255],[49,181,255],[31,112,179],[46,73,101],[36,193,177],[179,238,85],[255,194,68],[255,102,68]];
function color(z){
 const v=.5+.5*Math.asinh(clamp(z,-10,10)/.2)/Math.asinh(50);
 return 'rgb('+ramp(spectrum,v).join(',')+')';
}
function heatLegend(){
 const vals=[-10,-1,0,1,10];
 const steps=vals.map((z,i)=>100*(.5+.5*Math.asinh(z/.2)/Math.asinh(50)));
 document.querySelectorAll('.ruler span').forEach((n,j)=>n.style.left=steps[j]+'%');
 const key=document.querySelector('.ruler i');
 key.style.background='linear-gradient(90deg,'+spectrum.map((v,j)=>'rgb('+v.join(',')+') '+faceScale[j]*100+'%').join(',')+')';
 key.parentNode.title='고정 비선형 눈금 · 색은 ±10 N에서 포화됩니다. 숫자는 원값을 표시합니다.';
}
heatLegend();
function drawField(side,primary){
 const r=refs[side],c=r.canvas.getContext('2d'),tilt=tilted;
 c.setTransform(1.5,0,0,1.5,0,0);
 c.clearRect(0,0,460,406);
 const pinMode=pin(file.code),w=pinMode?11:8,h=pinMode?18.75:8;
 const points=r.points=file.points.positions.map((_,i)=>coord(i,true));
 const corners=[[-w,-h],[w,-h],[w,h],[-w,h]];
 function plate(offset,fill){
  c.lineWidth=1.75;c.strokeStyle='#446888';c.fillStyle=fill;c.beginPath();
  for(const [x,y] of corners)c.lineTo(...project(1.061*x,1.061*y,offset));
  c.closePath();c.fill();c.stroke();
 }
 if(tilt)plate(pinMode?4:2,'#192e48');
 plate(0,'#122c45');
 c.strokeStyle='#21435c';c.lineWidth=1.25;c.beginPath();
 for(const [i,j] of lines){c.moveTo(...points[i]);c.lineTo(...points[j])}c.stroke();
 let sum=[0,0,0],count=0,arrows=[],high=0;
 for(let i=0;i<77;i++){
  const idx=77*side+i,[x,y]=points[i],[fx,fy,fz]=valueAt(idx);
  sum[0]+=fx;sum[1]+=fy;sum[2]+=fz;
  const length=Math.hypot(fx,fy,fz);
  if(length)count++;
  const sat=Math.abs(fz)>=10;
  if(sat)high++;
  c.beginPath();
  const radius=(length?8.3+6.0*clamp(Math.asinh(Math.abs(fz)/.22)/4,0,1):4.7)*(pinMode?.82:1);
  c.arc(x,y,radius,0,Math.PI*2);c.fillStyle=length?color(fz):'#355673';c.fill();
  if(length){c.lineWidth=sat?2.6:1.6;c.strokeStyle=sat?'#fff1c2':'#9bd1db';c.stroke()}
  if(primary===idx){
   c.beginPath();c.arc(x,y,radius+4,0,Math.PI*2);
   c.lineWidth=2.7;c.strokeStyle='#fff';c.stroke();
  }
  const [dx,dy]=project(fx,fy,tilted?fz:0,true);
  const magnitude=tilted?length:Math.hypot(fx,fy);
  if(magnitude&&Math.hypot(dx,dy)>1e-9)arrows.push({idx,x,y,dx,dy,magnitude});
 }
 let drawn=0;
 if($('vectors').checked){
  arrows.sort((a,b)=>(b.idx===primary)-(a.idx===primary)||b.magnitude-a.magnitude);
  for(const v of arrows.slice(0,6)){
   const k=Math.hypot(v.dx,v.dy),u=v.dx/k,t=v.dy/k;
   const L=clamp(14+Math.asinh(v.magnitude/.12)*7.5,15,53);
   const x=v.x+u*9,y=v.y+t*9;
   const span=Math.min(L,u>0?(452-x)/u:u<0?(x-8)/-u:Infinity,t>0?(398-y)/t:t<0?(y-8)/-t:Infinity);
   if(span<7)continue;
   arrow(c,x,y,u*span,t*span,4.6,11,v.idx===primary?'#fff29f':'#e1f8ff');
   drawn++;
  }
 }
 c.font='500 20px -apple-system,sans-serif';c.fillStyle='#a5c5df';
 if(tilt){
  // A local triad, using the same projection as the force arrows.
  for(const [axis,xyz] of [['X',[1,0,0]],['Y',[0,1,0]],['Z',[0,0,1]]]){
   const [x,y]=project(...xyz,true),d=Math.hypot(x,y),u=x/d,v=y/d;
   c.beginPath();c.moveTo(50,335);c.lineTo(50+29*u,335+29*v);
   c.strokeStyle=axis==='Z'?'#ffca82':'#a5c5df';c.lineWidth=2.5;c.stroke();
   c.fillStyle=c.strokeStyle;c.fillText(axis,43+42*u,342+42*v);
  }
 }else{
  c.fillText('+Y ↑',13,28);c.textAlign='right';c.fillText('+X →',447,389);c.textAlign='left';
 }
 r.canvas.dataset.arrows=String(drawn);
 r.canvas.dataset.active=String(count);
 r.canvas.dataset.saturated=String(high);
 r.canvas.dataset.net=sum.join(',');
 r.out.textContent=fmt(norm(sum))+' N';
 r.out.title='77점의 벡터를 더한 합력의 크기 · X '+pretty(sum[0],3)+' / Y '+pretty(sum[1],3)+' / Z '+pretty(sum[2],3)+' N';
 r.summary.textContent=count?'힘이 걸린 점 '+count+' / 77'+(high?'  ·  색 범위 초과':''):'힘이 걸린 점 없음';
 r.card.classList.toggle('picked',primary!==null&&Math.floor(primary/77)===side);
}
function fmt(v){
 return Math.abs(v)>0&&Math.abs(v)<.005?Math.abs(v)<.0005?'<0.001':pretty(v,3):pretty(v);
}
function signed(v,p=3){
 if(!v)return '0.000';
 if(Math.abs(v)<.0005)return v.toExponential(1).replace('-','−');
 return sign(v,p);
}
function makePads(){
 refs=[];selected=null;planes.replaceChildren();lines=[];
 const xy=file.points.positions;
 for(let i=0;i<77;i++)for(let j=i+1;j<77;j++){
  const dx=xy[i][0]-xy[j][0],dy=xy[i][1]-xy[j][1];
  if(Math.hypot(dx,dy)<.393&&Math.abs(dx)<.28)lines.push([i,j]);
 }
 for(let s=0;s<2;s++){
  const card=node('div','padCard'),head=node('div','padTop'),title=node('strong','',sideName[s]+' 패드');
  const out=node('output'),canvas=node('canvas'),summary=node('small');
  canvas.width=690;canvas.height=609;canvas.tabIndex=0;
  canvas.setAttribute('aria-label',sideName[s]+' 패드의 77점. 방향키로 위치를 옮기고 Esc 키로 최대점 추적');
  canvas.setAttribute('role','slider');canvas.setAttribute('aria-valuemin','1');canvas.setAttribute('aria-valuemax','77');
  head.append(title,out);card.append(head,canvas,summary);planes.append(card);
  const info={card,out,canvas,summary,points:[]};refs.push(info);
  canvas.onclick=e=>{
   if(!ready)return;
   if(e.detail===0){choosePoint(s*77+38);return}
   const bounds=canvas.getBoundingClientRect(),k=Math.min(bounds.width/460,bounds.height/406);
   const x=(e.clientX-bounds.left-bounds.width/2)/k+230,y=(e.clientY-bounds.top-bounds.height/2)/k+203;
   let best;
   info.points.forEach(([u,v],j)=>{
    const d=Math.hypot(u-x,v-y);if(!best||d<best.d)best={i:j,d};
   });
   if(best&&best.d<40)choosePoint(s*77+best.i);
  };
  canvas.onkeydown=e=>{
   if(!ready)return;
   if(e.key==='Escape'){e.preventDefault();choosePoint(null);return}
   const dir={ArrowUp:[0,-1],ArrowDown:[0,1],ArrowLeft:[-1,0],ArrowRight:[1,0]}[e.key];
   const id=+(canvas.getAttribute('aria-valuenow')||1)-1;
   let next=id;
   if(dir){
    const [a,b]=info.points[id];let min=Infinity;
    info.points.forEach(([x,y],i)=>{
     const along=(x-a)*dir[0]+(y-b)*dir[1];
     if(along<2)return;
     const score=along+Math.abs((x-a)*dir[1]-(y-b)*dir[0])*2;
     if(score<min){min=score;next=i}
    });
   }else if(e.key==='Home')next=0;
   else if(e.key==='End')next=76;
   else return;
   e.preventDefault();choosePoint(s*77+next);
  };
 }
}
function choosePoint(idx){
 if(idx!==null){auto=false;stop()}
 selected=idx;showTouch();
}
function explain(count){
 if(pin(file.code))return count?'시작부터 핀을 쥐고 있습니다.':'해당 시점에 패드 힘이 없습니다.';
 const [face,finger,palm,self]=file.region.subarray(4*sample,4*sample+4);
 if(!face&&self&&count)return !tilted&&refs.every(r=>r.canvas.dataset.arrows==='0')&&$('vectors').checked?
  '패드끼리 맞닿았습니다. Z축 힘은 3D에서 화살표로 보입니다.':'집게 안에서 서로 맞닿아 생긴 힘입니다.';
 if(!face&&palm)return '손바닥에 닿았습니다. 패드에는 힘이 없습니다.';
 if(!face&&finger)return '손가락 몸체만 닿아 패드의 힘은 0 N입니다.';
 if(!count)return '이 시점에는 패드에 걸린 힘이 없습니다.';
 if(file.pulses.includes(sample))return '두 영상 사이에만 두드러진 짧은 접촉입니다.';
 if(!$('vectors').checked)return '색은 Z축 힘입니다. 한 점을 누르면 세 축을 읽을 수 있습니다.';
 return tilted?'화살표는 세 축의 힘을 비스듬히 본 방향입니다.':'색은 Z축 힘, 화살표는 표면을 미는 방향입니다.';
}
function showTouch(){
 if(!file||!ready||sample<0||!refs.length)return;
 payload.fill(0);
 const s=file.points;let best=-1,max=0;
 const a=s.offsets[sample],b=s.offsets[sample+1];
 for(let j=a;j<b;j++){
  const id=s.ids[j],v=triplet(s.xyz,3*j);
  payload.set(v,id*3);const magnitude=norm(v);
  if(magnitude>max){max=magnitude;best=id}
 }
 const primary=selected??(best>=0?best:null);
 for(let side=0;side<2;side++){
  drawField(side,primary);
  const id=primary!==null&&Math.floor(primary/77)===side?primary%77:38;
  refs[side].canvas.setAttribute('aria-valuenow',String(id+1));
  refs[side].canvas.setAttribute('aria-valuetext',sideName[side]+' '+(id+1)+'번, X Y Z '+Array.from(valueAt(side*77+id),v=>signed(v)).join(', ')+' N');
 }
 $('siteID').textContent=primary===null?'점 선택':sideName[Math.floor(primary/77)]+' #'+(primary%77+1);
 $('siteID').title=primary===null?'패드 위의 점을 선택하세요.':'패드 중심 기준 X, Y '+coord(primary).map(v=>pretty(v,2)).join(', ')+' mm';
 $('follow').setAttribute('aria-pressed',String(selected===null));
 $('follow').textContent=selected!==null?'자동 추적':'최대점';
 const v=primary===null?null:valueAt(primary);
 $('xyz').dataset.id=primary===null?'':String(primary);
 $('xyz').dataset.vector=v?Array.from(v).join(','):'';
 $('xyz').querySelectorAll('b').forEach((el,i)=>el.textContent=v?signed(v[i]):'—');
 // An archive-only explanation link. It never changes the tactile recording.
 const large=!pin(file.code)&&Math.max(file.net[0][sample],file.net[1][sample])>200;
 $('touchHelp').hidden=large;
 $('peakLink').hidden=!large;
 $('touchHelp').textContent=explain(b-a);
 $('sensorTime').textContent='촉각 '+timestamp(sample);
 $('previous').disabled=sample===0;$('next').disabled=sample===file.last;
 $('viewer').dataset.sample=sample;
 $('cursor').style.left=(100*sample/file.last)+'%';
 $('videoTime').textContent=(frame*file.dt).toFixed(file.stride===1?3:2)+'초 영상';
 $('videoTime').classList.toggle('held',sample!==frame*file.stride);
 $('videoTime').title=sample===frame*file.stride?'같은 시점':'이 시각의 영상이 없어 직전 프레임을 유지합니다.';
}
function drawHistory(){
 const graph=$('trace'),c=graph.getContext('2d'),h=graph.height,w=graph.width;
 const max=Math.max(.1,...file.net[0],...file.net[1]);
 const y=v=>h-10-(h-26)*Math.asinh(v/.1)/Math.asinh(max/.1);
 c.clearRect(0,0,w,h);
 c.strokeStyle='#dfeaf8';c.lineWidth=2;
 for(let i=0;i<=4;i++){c.beginPath();c.moveTo(i*w/4,2);c.lineTo(i*w/4,h-9);c.stroke()}
 for(let i=0;i<3;i++){c.beginPath();c.moveTo(0,10+i*(h-20)/2);c.lineTo(w,10+i*(h-20)/2);c.stroke()}
 for(const tick of file.pulses){
  c.fillStyle='#dbecff';c.fillRect(tick*w/file.last-10,2,20,h-12);
 }
 for(let side=0;side<2;side++){
  c.strokeStyle=signColors[side];c.lineWidth=3.9;c.lineJoin='round';
  if(side)c.setLineDash([12,5]);c.beginPath();
  file.net[side].forEach((v,j)=>c.lineTo(j*w/file.last,y(v)));
  c.stroke();c.setLineDash([]);
 }
 for(const tick of file.pulses){
  const x=tick*w/file.last,v=Math.max(file.net[0][tick],file.net[1][tick]);
  c.beginPath();c.arc(x,y(v),7.5,0,Math.PI*2);
  c.fillStyle='#1150d8';c.fill();c.lineWidth=3;c.strokeStyle='#fff';c.stroke();
 }
 graph.title='패드별 합력 크기 0 ~ '+fmt(max)+' N · 높이는 비선형 눈금 · 한 점을 고르면 해당 시점으로 이동합니다.';
}
function timestamp(t){return (t*file.dt/file.stride).toFixed(file.stride===1?3:2)+'초'}
function paint(i,force=false,t=undefined){
 if(!file||!ready)return;
 i=clamp(Math.round(i),0,file.n-1);
 if(t==null)t=i*file.stride;
 t=clamp(Math.round(t),i*file.stride,Math.min(file.last,(i+1)*file.stride-1));
 if(i===frame&&t===sample&&!force)return;
 const change=i!==frame||force;
 frame=i;sample=t;seek.value=t;
 $('clock').textContent=timestamp(t)+' / '+timestamp(file.last);
 seek.setAttribute('aria-valuetext',timestamp(t));
 $('viewer').dataset.frame=String(i);
 showTouch();
 if(change)otherSignals(i);
 markers();
}


function details(code){
 const insertion=pin(code);
 $('reason').textContent=byCode[code][2];
 $('cameraA').textContent='1 외부 A · '+(ext(code)?'위쪽':insertion?'기본':'사선');
 $('cameraB').textContent='2 외부 B · '+(code==='Heat'?'사선':code==='lab'?'오른쪽':insertion?'반대편':'왼쪽 위');
 $('depth').textContent='깊이 '+(insertion?'70–500':ext(code)?'195–2,000':'70–2,000')+' mm';
 $('note').textContent=insertion?'저장 시연 · 22 ms 간격. 핀을 잡은 초기 하중도 보입니다.':'이전 패드 기록 · 영상은 50 ms, 촉각은 10 ms 간격입니다. 중간에는 직전 영상을 보여 줍니다.';
 $('jump').textContent=insertion?'삽입 구간':'접촉 순간';
 $('geometries').hidden=insertion;
 $('geoNote').textContent=insertion?'M3L · 원본 집게':'이전 패드 · 저장 시연';
 for(const b of $('geometries').children)b.setAttribute('aria-pressed',String(b.dataset.geo===preGeo));
 $('previous').textContent=insertion?'−22 ms':'−10 ms';
 $('next').textContent=insertion?'+22 ms':'+10 ms';
}
function canPlay(){return ready&&visible&&near&&auto&&!document.hidden&&!preventPlay}
function buttons(){
 const playing=!vid.paused&&!vid.ended;
 $('play').textContent=playing?'일시정지':'재생';
 $('play').setAttribute('aria-label',playing?'일시정지':'재생');
 $('listen').textContent=vid.muted?'소리 켜기':'소리 끄기';
 $('listen').setAttribute('aria-pressed',String(!vid.muted));
}
function cancelWatch(){
 if(videoId!=null)vid.cancelVideoFrameCallback(videoId);
 if(traceId!=null)cancelAnimationFrame(traceId);traceId=null;
 if(rafId!=null)cancelAnimationFrame(rafId);
 videoId=rafId=null;
}
function watch(){
 cancelWatch();
 if(!file||!ready||vid.paused||vid.ended)return;
 if(file.stride>1){
  const read=()=>{
   if(!ready||!file||vid.paused||vid.ended)return;
   if(!vid.seeking){
    const t=clamp(Math.floor((vid.currentTime/file.dt)*file.stride+1.e-5),0,file.last);
    const i=Math.floor(t/file.stride);
    if(i===frame||!('requestVideoFrameCallback' in vid))paint(i,false,t);
   }
   traceId=requestAnimationFrame(read);
  };
  traceId=requestAnimationFrame(read);
 }
 if('requestVideoFrameCallback' in vid){
  videoId=vid.requestVideoFrameCallback((_,v)=>{
   videoId=null;if(!vid.seeking)paint(Math.round(v.mediaTime/file.dt));watch();
  });
 }else{
  rafId=requestAnimationFrame(()=>{
   rafId=null;if(!vid.seeking)paint(Math.floor(vid.currentTime/file.dt+.0001),false,Math.floor(vid.currentTime*file.stride/file.dt+.0001));watch();
  });
 }
}
function stop(){
 vid.pause();cancelWatch();buttons();
}
function playNow(){
 if(!canPlay()||vid.seeking||!vid.paused)return;
 const active=token;
 const task=vid.play();
 if(task)task.then(()=>{if(active===token)buttons()}).catch(e=>{
  if(active!==token||e.name==='AbortError')return;
  auto=false;buttons();
 });
}
function go(t){
 if(!file||!ready)return;
 auto=false;stop();
 requested=clamp(Math.round(t),0,file.last);wanted=Math.floor(requested/file.stride);
 const dest=(requested/file.stride+.14/file.stride)*file.dt;
 if(Math.abs(vid.currentTime-dest)<.0001&&!vid.seeking){paint(wanted,true,requested);requested=null;return}
 vid.currentTime=dest;
}
function fail(text){
 stop();ready=false;$('viewer').setAttribute('aria-busy','false');
 $('loading').hidden=false;$('loading').textContent=text;
 for(const b of [$('play'),$('jump'),seek,$('listen'),$('next'),$('previous'),$('speed'),$('follow')])b.disabled=true;
}
async function choose(code,opts={}){
 if(!known(code))return;
 const request=++token;
 stop();ready=false;file=null;frame=sample=-1;selected=requested=null;pulseIndex=0;
 vid.onloadedmetadata=vid.onloadeddata=vid.onerror=null;
 vid.muted=true;auto=!!opts.auto&&!reduced.matches;clip.value=code;
 quad.style.setProperty('--ratio',ext(code)?'4/3':'1');
 $('viewer').setAttribute('aria-busy','true');$('viewer').dataset.scene=code;
 $('viewer').removeAttribute('data-frame');
 $('loading').hidden=false;$('loading').textContent='장면을 불러오는 중';
 for(const b of [$('play'),$('jump'),seek,$('listen'),$('next'),$('previous'),$('speed'),$('follow')])b.disabled=true;
 planes.replaceChildren();refs=[];$('pulse').hidden=true;$('viewer').removeAttribute('data-sample');
 $('trace').getContext('2d').clearRect(0,0,1450,170);$('siteID').textContent='점 선택';$('videoTime').textContent='';
 $('xyz').querySelectorAll('b').forEach(b=>b.textContent='—');
 $('sensorTime').textContent='';$('touchHelp').textContent='';$('peak').textContent='';$('clock').textContent='…';
 ctx.clearRect(0,0,32,24);sound.clearRect(0,0,660,234);dots.getContext('2d').clearRect(0,0,dots.width,dots.height);
 details(code);buttons();
 window.dispatchEvent(new CustomEvent('clipchange',{detail:code}));
 try{
  const d=await dataFor(!pin(code)&&preGeo==='stock'?'stock_'+code:code);if(request!==token)return;
  file=d;
  seek.max=d.last;
  $('viewer').dataset.geometry=d.geometry;
  makePads();drawHistory();
  $('pulse').hidden=!d.pulses.length;
  $('pulse').textContent='짧은 접촉 보기';
  $('pulse').title='그래프의 파란 점은 양 끝의 패드 합력이 0.01 N 이하이고 그사이에 이 값을 넘은 시점입니다.';
  if(!d.pulses.length&&code==='Heat')$('reason').textContent='그릇을 집을 때 손목 영상과 양쪽 패드의 힘을 비교해 보세요.';
  dots.width=1000;dots.height=Math.round(1000*d.height/d.width);
  requested=opts.at!=null?clamp(opts.at,0,d.last):d.focus*d.stride;
  wanted=Math.floor(requested/d.stride);
  if(opts.at!==null&&opts.at!==undefined&&d.pulses.includes(requested))pulseIndex=d.pulses.indexOf(requested)+1;
  vid.onerror=()=>{if(request===token)fail('영상을 불러오지 못했습니다. 장면을 다시 선택해 주세요.')};
  vid.onloadedmetadata=()=>{
   if(request!==token)return;
   if(Math.abs(vid.duration-d.n*d.dt)>.18){fail('영상과 기록의 길이가 다릅니다.');return}
   vid.playbackRate=+$('speed').value;
   vid.currentTime=(requested+.14)*d.dt/d.stride;
  };
  vid.onloadeddata=()=>{if(request===token&&!vid.seeking)syncSeek()};
  vid.src='media/sync/'+d.video+'?v=4';vid.preload='auto';vid.load();
 }catch(e){if(request===token)fail('기록을 불러오지 못했습니다. 최신 브라우저에서 다시 열어 주세요.')}
}
function syncSeek(){
 if(!file||vid.readyState<2||vid.seeking)return;
 const frameAt=clamp(Math.floor(vid.currentTime/file.dt+.0001),0,file.n-1);
 // Either loadeddata or seeked may arrive first. A repeated event must never
 // round a chosen between-frame touch timestamp down to the preceding image.
 if(requested!=null&&frameAt!==wanted)return;
 if(!ready){
  if(requested==null)return;
  ready=true;$('viewer').setAttribute('aria-busy','false');$('loading').hidden=true;
  for(const b of [$('play'),$('jump'),seek,$('listen'),$('next'),$('previous'),$('speed'),$('follow')])b.disabled=false;
 }
 const actualTick=Math.floor(vid.currentTime*file.stride/file.dt+.0001);
 const tick=requested??actualTick;
 paint(frameAt,true,tick);requested=null;buttons();playNow();
}
vid.addEventListener('seeked',syncSeek);
vid.addEventListener('seeking',markers);
vid.addEventListener('playing',()=>{buttons();watch()});
vid.addEventListener('pause',()=>{cancelWatch();buttons()});
vid.addEventListener('volumechange',buttons);
$('play').onclick=()=>{
 auto=vid.paused;
 if(auto){near=true;playNow()}else stop();
};
$('listen').onclick=()=>{vid.muted=!vid.muted;if(!vid.muted&&vid.paused){auto=true;near=true;playNow()}buttons()};
$('markers').onchange=markers;
$('jump').onclick=()=>{selected=null;go(file.focus*file.stride)};
$('previous').onclick=()=>go((requested??sample)-1);
$('next').onclick=()=>go((requested??sample)+1);
$('pulse').onclick=()=>{
 if(!ready||!file.pulses.length)return;
 selected=null;go(file.pulses[pulseIndex++%file.pulses.length]);
 if(file.pulses.length>1)$('pulse').textContent='다음 짧은 접촉';
};
$('speed').onchange=()=>vid.playbackRate=+$('speed').value;
$('history').onclick=e=>{
 if(!ready)return;
 const box=$('trace').getBoundingClientRect();
 go((e.clientX-box.left)/box.width*file.last);
};
$('follow').onclick=()=>choosePoint(null);
$('vectors').onchange=showTouch;
for(const b of $('touchPick').children)b.onclick=()=>{
 tilted=b.dataset.view==='tilt';
 for(const a of $('touchPick').children)a.setAttribute('aria-pressed',String(a===b));
 showTouch();
};
for(const b of $('geometries').children)b.onclick=()=>{
 if(b.dataset.geo===preGeo)return;
 preGeo=b.dataset.geo;choose(clip.value,{auto:false,at:sample>=0?sample:null});
};
seek.oninput=()=>go(+seek.value);
function selectFromPage(k){
 if(!known(k))return;
 if(file&&k===file.code&&ready){selected=null;go(file.focus*file.stride);return}
 choose(k,{auto:false});
}
clip.onchange=()=>selectFromPage(clip.value);
for(const a of document.querySelectorAll('[data-scene]')){
 a.addEventListener('click',e=>{
  if(e.ctrlKey||e.metaKey||e.altKey||e.shiftKey)return;
  e.preventDefault();selectFromPage(a.dataset.scene);$('streams').scrollIntoView();
 });
}
const inView=new IntersectionObserver(([entry])=>{
 near=entry.isIntersecting;if(near)playNow();else stop();
},{threshold:.01});
inView.observe(quad);
document.addEventListener('visibilitychange',()=>{
 visible=!document.hidden;reelState();if(visible)playNow();else stop();
});
reduced.addEventListener?.('change',e=>{
 if(e.matches){auto=false;rotations=false;reelState();stop()}
});
const raw=query.get('scene')||query.get('case')||'Heat';
const key=raw.replace(/^(stock_|m3l_|fitted_)/,'');
const initial=known(key)?key:'Heat';
preGeo=(raw.startsWith('stock_')||query.get('geometry')==='stock')?'stock':'fitted';
const at=query.has('tick')&&/^\d+$/.test(query.get('tick'))?+query.get('tick'):null;
choose(initial,{auto:!query.has('contact')&&at===null&&!query.has('scene'),at});
if(['#patches','#sensors','#sync','#contact'].includes(location.hash))$('streams').scrollIntoView();
if(location.hash==='#install')$('install').open=true;
})();
