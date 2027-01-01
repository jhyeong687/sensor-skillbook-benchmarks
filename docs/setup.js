/* Saved simulation records only. No external scripts, cookies, or simulator calls. */
'use strict';
(()=>{
const $=id=>document.getElementById(id);
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const query=new URLSearchParams(location.search);
const table=[
 ['G2','접시를 스토브 앞으로 밀기','접시는 손가락 옆면으로도 밀 수 있어요. 접촉 순간에 손 전체와 패드의 힘을 비교해 보세요.'],
 ['O1','수프 캔을 바구니에 넣기','둥근 캔을 들어 올릴 때 양쪽 손가락에 걸리는 힘을 비교해 보세요.'],
 ['O2','크림치즈 상자를 바구니에 넣기','상자의 평평한 면을 집습니다. 광학 화면에서는 패드와 겹친 부분의 굴곡이 보입니다.'],
 ['G1','가운데 서랍 열기','손잡이를 당길 때 손끝 패드가 닿지 않아도 손가락 옆면에는 힘이 걸립니다.'],
 ['G3','스토브 켜기','스위치를 미는 짧은 순간에 손가락에 걸리는 힘의 방향을 볼 수 있습니다.'],
 ['G4','와인병을 랙에 놓기','병을 잡고 놓을 때 손가락의 힘과 접촉 위치가 어떻게 바뀌는지 살펴보세요.'],
 ['S1','탁자 중앙의 검은 그릇 옮기기','탁자 위에 드러난 그릇을 집습니다. 위 서랍 속 그릇과 손목 시야를 비교해 보세요.'],
 ['S2','위 서랍 속 검은 그릇 옮기기','서랍이 그릇을 가릴 때 두 외부 카메라와 손목 시야를 비교해 보세요.'],
 ['K1','전자레인지 열기','손바닥 쪽에 문이 닿으면 손끝 패드만으로는 힘을 읽기 어렵습니다.'],
 ['K2','책을 정리함 앞칸에 넣기','책을 끼울 때 패드와 손바닥에 걸리는 힘을 따로 볼 수 있습니다.'],
 ['L1','스토브를 켜고 모카포트 올리기','스위치를 누르는 순간과 모카포트를 잡는 순간에 힘이 걸리는 부위가 다릅니다.'],
 ['L2','아래 서랍에 그릇을 넣고 닫기','그릇을 집고 서랍을 닫습니다. 손끝과 손가락 몸체의 역할이 달라집니다.'],
 ['T1','앞 그릇을 접시에 놓기','세 그릇 중 앞에 있는 그릇을 옮깁니다. 지시문과 위치만으로 결정하는 대조 과제입니다.'],
 ['T2','가운데 그릇을 접시에 놓기','세 그릇 중 가운데 그릇을 옮깁니다. 온도 단서는 주지 않습니다.'],
 ['T3','뒤 그릇을 접시에 놓기','세 그릇 중 뒤에 있는 그릇을 옮깁니다. 온도 단서는 주지 않습니다.'],
 ['Heat','따뜻한 그릇 고르기','위에서 본 접시가 로봇 팔에 가려집니다. 같은 순간의 사선 화면과 열화상을 보세요.'],
 ['20100','핀 끼우기 · A','이미 핀을 쥔 채 시작합니다. 양쪽 패드의 좁은 접촉 띠와 힘의 방향을 보세요.'],
 ['20101','핀 끼우기 · B','이미 핀을 쥔 채 시작합니다. 좁은 접촉 띠의 각 칸을 짚으면 세 축의 힘을 읽을 수 있습니다.'],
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
   if(!v.src)v.src='media/turntables/'+v.dataset.film+'.mp4?v=3';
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
let file,frame=-1,mode='link',token=0,wanted=0,near=false,ready=false,auto=!reduced.matches,visible=true,videoId=null,rafId=null;
let refs=[],selected=null,gridArray=new Float32Array(6144);
let preventPlay=false;
window.sensorClip=async(key,blob)=>{
 const task=tasks.get(key);if(!task)return;
 try{
  const stream=new Blob([bytes(blob)]).stream().pipeThrough(new DecompressionStream('gzip'));
  const d=JSON.parse(await new Response(stream).text());
  if(d.code!==key||d.circles.length!==d.n)throw Error('기록 길이 불일치');
  d.heat=new Int16Array(bytes(d.heat).buffer);d.wave=new Int16Array(bytes(d.wave).buffer);
  if(d.heat.length!==768*d.n||d.wave.length!==2*Math.round((d.n-1)*d.dt*1000))throw Error('신호 길이 불일치');
  for(const k of ['link','pad'])if(d[k])d[k].values=new Float32Array(bytes(d[k].values).buffer);
  if(d.gridForce)d.gridForce=new Float32Array(bytes(d.gridForce).buffer);
  d.cells.cells=new Uint16Array(bytes(d.cells.cells).buffer);
  d.cells.xyz=new Float32Array(bytes(d.cells.xyz).buffer);
  if(d.optical)d.optical=d.optical.map(row=>row.map(q=>typeof q==='string'?bytes(q):q));
  task.resolve(d);
 }catch(e){task.reject(e)}
};
function dataFor(name){
 if(tasks.has(name))return tasks.get(name).promise;
 const s=document.createElement('script');
 let resolve,reject;
 const promise=new Promise((yes,no)=>{resolve=yes;reject=no});
 tasks.set(name,{promise,resolve,reject});s.src='data/readouts/'+name+'.js?v=3';
 s.onerror=()=>{tasks.delete(name);s.remove();reject(Error('기록 파일을 열 수 없습니다.'))};
 s.onload=()=>s.remove();document.head.append(s);
 return promise;
}
const therm=[[16,28,79],[75,62,143],[178,67,129],[237,122,73],[255,222,106],[255,255,221]];
function ramp(colors,t){
 const z=clamp(t,0,1)*(colors.length-1),j=Math.min(colors.length-2,Math.floor(z));
 return colors[j].map((v,k)=>Math.round(v+(colors[j+1][k]-v)*(z-j)));
}
const pressure=[[34,80,216],[139,193,255],[213,225,250],[255,191,103],[235,80,45]];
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
 if(!file||frame<0||!$('markers').checked||vid.seeking||!ready)return;
 const colors=['#2d7eff','#ff9e41','#2d7eff','#ff9e41','#35c7a4'];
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
 c.strokeStyle='rgba(255,255,255,.9)';c.lineWidth=width+3;path();c.stroke();c.strokeStyle=color;c.lineWidth=width;path();c.stroke();c.restore();
}
function forceDial(canvas,v,palm){
 const c=canvas.getContext('2d'),[x,y,z]=v,xy=Math.hypot(x,y);
 c.clearRect(0,0,200,200);
 c.fillStyle='#fff';c.strokeStyle='#d3def1';c.lineWidth=2;
 c.beginPath();c.arc(100,100,86,0,2*Math.PI);c.fill();c.stroke();
 c.strokeStyle='#cddbf1';c.beginPath();c.moveTo(14,100);c.lineTo(186,100);c.moveTo(100,14);c.lineTo(100,186);c.stroke();
 if(Math.abs(z)>.00001){
  c.fillStyle='rgb('+ramp(pressure,.5+z/80).join(',')+')';c.beginPath();c.arc(100,100,15+46*Math.sqrt(Math.min(1,Math.abs(z)/40)),0,2*Math.PI);c.fill();
 }
 const rad=82*Math.min(1,Math.asinh(xy/2)/Math.asinh(40/2));
 if(xy>1.e-5)arrow(c,100,100,x*rad/xy,-y*rad/xy,6,15);
 c.fillStyle='#153e77';c.beginPath();c.arc(100,100,5,0,Math.PI*2);c.fill();
 const detail='X '+sign(x)+' N · Y '+sign(y)+' N · Z '+sign(z)+' N';
 canvas.setAttribute('aria-label',detail);canvas.title=detail;
}
function newPads(k){
 mode=k;selected=null;planes.replaceChildren();refs=[];
 const isForce=k==='link'||k==='pad',count=k==='link'?3:2;
 planes.style.setProperty('--n',count);
 const names=k==='link'?['왼손가락','오른손가락','손바닥']:['왼쪽 패드','오른쪽 패드'];
 for(let j=0;j<count;j++){
  const item=node('div',isForce?'force-tile':'gel-tile'),title=node('strong','',names[j]);
  const canvas=node('canvas',isForce?'vector':k==='grid'?'map':'gel');
  const out=node('output'),sub=node('small');
  canvas.width=canvas.height=isForce?200:k==='grid'?512:32;
  item.append(title,canvas);
  if(isForce){
   item.append(out,sub);item.tabIndex=0;
   item.setAttribute('role','button');
   item.onclick=()=>{auto=false;stop();selected=selected===j?null:j;showTouch()};
   item.onkeydown=e=>{
    if(e.key==='Enter'||e.key===' '){e.preventDefault();item.click()}
    if(e.key==='Escape'){selected=null;showTouch()}
   };
  }
  else title.append(out);
  if(k==='grid'){
   if(pin(file.code))canvas.width=300;
   canvas.tabIndex=0;
   canvas.setAttribute('aria-label',names[j]+'의 접촉 격자. 방향키로 칸 선택');
   canvas.onclick=e=>{
    auto=false;stop();const r=canvas.getBoundingClientRect();
    selected=[j,clamp(Math.floor((e.clientX-r.left)*32/r.width),0,31),clamp(Math.floor((e.clientY-r.top)*32/r.height),0,31)];
    showTouch();
   };
   canvas.onkeydown=e=>{
    if(!['ArrowUp','ArrowDown','ArrowLeft','ArrowRight','Escape'].includes(e.key))return;
    e.preventDefault();
    if(e.key==='Escape')selected=null;
    else{
     const v=selected&&selected[0]===j?selected:[j,15,15];
     selected=[j,clamp(v[1]+(e.key==='ArrowRight')-(e.key==='ArrowLeft'),0,31),clamp(v[2]+(e.key==='ArrowDown')-(e.key==='ArrowUp'),0,31)];
    }
    showTouch();
   };
  }
  planes.append(item);refs.push({canvas,out,sub,item});
 }
 for(const b of $('touchPick').children)b.setAttribute('aria-pressed',String(b.dataset.show===mode));
 $('scale').hidden=k==='optical';
 $('scaleName').textContent=k==='grid'?'Z −2':'Z −40';
 $('scaleEnd').textContent=k==='grid'?'+2 N/칸':'+40 N';
 if(frame>=0)showTouch();
}
function gridPaint(canvas,side){
 const c=canvas.getContext('2d'),offset=side*3072,cw=canvas.width,stride=cw/32;
 const sum=[0,0,0];let count=0;
 c.fillStyle='#112642';c.fillRect(0,0,cw,512);
 const boxes=new Map(),flip=!pin(file.code);
 c.strokeStyle='#213b59';c.lineWidth=1;
 c.beginPath();
 for(let k=1;k<32;k++){c.moveTo(k*stride,0);c.lineTo(k*stride,512);c.moveTo(0,k*16);c.lineTo(cw,k*16)}
 c.stroke();
 for(let i=0;i<1024;i++){
  const [x,y,z]=triplet(gridArray,offset+3*i);
  if(x===0&&y===0&&z===0)continue;
  const col=i%32,row=flip?31-(i>>5):i>>5;
  const posX=stride*col,posY=16*row;
  sum[0]+=x;sum[1]+=y;sum[2]+=z;count++;
  c.fillStyle='rgb('+ramp(pressure,.5+z/4).join(',')+')';c.fillRect(posX+.5,posY+.5,stride-.5,15.5);
  const mag=Math.hypot(x,y);
  const tile=(row>>2)*8+(col>>2);
  if(mag>.00001&&(!boxes.has(tile)||mag>boxes.get(tile)[0]))boxes.set(tile,[mag,posX+stride/2,posY+8,x,y]);
 }
 for(const [mag,x,y,a,b] of boxes.values()){
  const r=9+27*Math.min(1,Math.asinh(mag/.03)/Math.asinh(2/.03));
  // M3L displays increasing pad z down. Site tangent Y points along negative local z.
  const x1=clamp(x+a*r/mag,5,cw-5),y1=clamp(y-b*r/mag,5,507);
  arrow(c,x,y,x1-x,y1-y,4.5,11);
 }
 if(selected&&selected[0]===side){
  c.strokeStyle='#fff';c.lineWidth=3;c.strokeRect(stride*selected[1]-3,16*selected[2]-3,stride+6,22);
 }
 canvas.dataset.active=String(count);
 return sum;
}
function showTouch(){
 const i=frame;
 if(!file||i<0||!refs.length)return;
 const help=$('touchHelp'),time=$('sensorTime');
 const moment=ms=>(i*file.dt-ms/1000).toFixed(pin(file.code)?3:2)+'초';
 time.removeAttribute('title');time.textContent='촉각 '+moment(0);
 if(mode==='link'||mode==='pad'){
  const rep=file[mode];
  const age=rep.delay[i];
  let active=false;
  refs.forEach(({canvas,out,sub,item},j)=>{
   const v=triplet(rep.values,(i*rep.rowCount+j)*3);
   forceDial(canvas,v,j===2);
   if(norm(v)>.00001)active=true;
   out.textContent=pretty(norm(v))+' N';
   sub.textContent='Z '+sign(v[2])+' N';
   item.title=canvas.title;item.setAttribute('aria-pressed',String(selected===j));
   item.dataset.vector=Array.from(v).join(',');
  });
  time.textContent='촉각 '+moment(age);
  help.textContent=active?'화살표는 X·Y, 색은 Z축 힘입니다. 눌러서 세 값을 보세요.':'이 구간의 대표 접촉력은 0 N입니다.';
  if(mode==='pad'&&!active&&file.link){
   const v=file.link.values.subarray(9*i,9*i+9);
   if(v.some(f=>Math.abs(f)>.001))help.textContent='같은 구간의 손 전체에는 힘이 잡힙니다.';
  }
  if(Number.isInteger(selected))help.textContent=refs[selected].canvas.title;
  time.removeAttribute('title');
  if(age>0)time.title='영상보다 '+age+'ms 앞선 대표값';
  else time.title='영상과 같은 시점';
 }else if(mode==='optical'){
  let flat=true,unsupported=false;
  refs.forEach(({canvas,out},side)=>{
   const rgb=file.optical[i][side];
   const c=canvas.getContext('2d'),img=c.createImageData(32,32);
   if(rgb===null){canvas.setAttribute('aria-label','가상 광학 촉각 · 측정 불가');c.clearRect(0,0,32,32);out.textContent='측정 불가';unsupported=true;return}
   const constant=Number.isInteger(rgb);
   if(!constant)flat=false;
   for(let t=0;t<1024;t++){
    for(let j=0;j<3;j++)img.data[4*t+j]=constant?rgb:rgb[3*((31-(t>>5))*32+t%32)+j];
    img.data[4*t+3]=255;
   }
   c.putImageData(img,0,0);out.textContent=constant?'평면':'눌림';
   canvas.setAttribute('aria-label',out.textContent+' · 가상 광학 촉각 RGB');
  });
  help.textContent=unsupported?'안쪽 면의 겹침을 계산할 수 없는 패드는 비워 둡니다.':flat?'안쪽 패드 면에 보이는 눌림이 없습니다.':'패드의 눌림 모양을 빛으로 표현한 모사 영상입니다.';
 }else{
  const c=file.cells;gridArray.fill(0);
  for(let t=c.ofs[i];t<c.ofs[i+1];t++)gridArray.set(triplet(c.xyz,3*t),3*c.cells[t]);
  let any=false;
  refs.forEach(({canvas,out},j)=>{
   const result=gridPaint(canvas,j);out.textContent=pretty(norm(result))+' N';
   if(+canvas.dataset.active)any=true;
  });
  if(selected){
   const [s,x,y]=selected,r=pin(file.code)?y:31-y;
   const v=triplet(gridArray,3*(s*1024+r*32+x));
   help.textContent=(s?'오른쪽':'왼쪽')+' '+(x+1)+','+(y+1)+' · X '+sign(v[0])+'  Y '+sign(v[1])+'  Z '+sign(v[2])+' N';
  }else help.textContent=any?'칸을 짚으면 X·Y·Z 힘을 읽을 수 있습니다.':'현재 패드에 접촉한 칸이 없습니다.';
 }
}
function paint(i,force=false){
 if(!file||!ready)return;
 i=clamp(Math.round(i),0,file.n-1);
 if(i===frame&&!force)return;
 frame=i;seek.value=i;
 const p=pin(file.code)?3:2;
 $('clock').textContent=(i*file.dt).toFixed(p)+' / '+((file.n-1)*file.dt).toFixed(p)+'초';
 seek.setAttribute('aria-valuetext',momentValue(i));
 $('viewer').dataset.frame=String(i);
 showTouch();otherSignals(i);markers();
}
function momentValue(i){return (file.dt*i).toFixed(3)+'초'}
function touchButtons(preferred){
 const row=$('touchPick');row.replaceChildren();
 const choices={link:'손 전체',pad:'패드',grid:'격자',optical:'광학'};
 const allowed=Object.keys(choices).filter(k=>file[k]||k==='grid');
 for(const k of allowed){
  const b=node('button','',choices[k]);b.type='button';b.dataset.show=k;b.onclick=()=>newPads(k);
  if(allowed.length===1){b.disabled=true;b.textContent='32 × 32 격자'}
  row.append(b);
 }
 newPads(allowed.includes(preferred)?preferred:allowed[0]);
}
const labels={
 G2:'접시를 밀 때 손가락 옆면이 닿습니다. 접촉 순간에 ‘손 전체’와 ‘패드’를 비교해 보세요.',
 Heat:'접시가 팔에 가려질 때 위쪽과 사선 화면이 어떻게 다른지 보세요. 고정 구성에서는 사선 화면을 씁니다.'
};
function details(code){
 const insertion=pin(code);
 $('reason').textContent=labels[code]||byCode[code][2];
 if(legacyFitted&&code===initial)$('reason').textContent='이전 보정 형상 링크입니다. 현재는 같은 과제의 원본 충돌 형상에서 접촉한 순간을 보여 줍니다.';
 $('cameraA').textContent='1 외부 A · '+(ext(code)?'위쪽':insertion?'기본':'사선');
 $('cameraB').textContent='2 외부 B · '+(code==='Heat'?'사선':code==='lab'?'오른쪽':insertion?'반대편':'왼쪽 위');
 $('depth').textContent='깊이 '+(insertion?'70–500':ext(code)?'195–2,000':'70–2,000')+' mm';
 $('note').textContent=code==='lab'?'이 시연은 양쪽 패드 기록을 표시합니다. 열화상과 소리는 가상 신호입니다.':insertion?'핀을 쥔 상태의 힘도 포함합니다. 열화상과 소리는 가상 신호입니다.':'원은 영상 시점의 접촉 위치입니다. 대표 힘의 시각은 최대 0.04초 앞설 수 있습니다.';
 $('jump').textContent=code==='Heat'?'가리는 순간':insertion?'삽입 구간':'접촉 순간';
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
 if(rafId!=null)cancelAnimationFrame(rafId);
 videoId=rafId=null;
}
function watch(){
 cancelWatch();
 if(!file||!ready||vid.paused||vid.ended)return;
 if('requestVideoFrameCallback' in vid){
  videoId=vid.requestVideoFrameCallback((_,v)=>{
   videoId=null;if(!vid.seeking)paint(v.mediaTime/file.dt);watch();
  });
 }else{
  rafId=requestAnimationFrame(()=>{
   rafId=null;if(!vid.seeking)paint(Math.floor(vid.currentTime/file.dt+.0001));watch();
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
function go(i,manual=true){
 if(!file||!ready)return;
 if(manual){auto=false;stop()}
 wanted=clamp(Math.round(i),0,file.n-1);
 // Seek inside the requested encoded frame, never to the following boundary.
 const t=(wanted+.18)*file.dt;
 if(Math.abs(vid.currentTime-t)<.0001&&!vid.seeking){paint(wanted,true);return}
 vid.currentTime=t;
}
function fail(text){
 stop();ready=false;$('viewer').setAttribute('aria-busy','false');
 $('loading').hidden=false;$('loading').textContent=text;
 for(const b of [$('play'),$('jump'),seek,$('listen')])b.disabled=true;
}
async function choose(code,opts={}){
 if(!known(code))return;
 const request=++token;
 stop();ready=false;file=null;frame=-1;
 vid.onloadedmetadata=vid.onloadeddata=vid.onerror=null;
 vid.muted=true;auto=!!opts.auto&&!reduced.matches;clip.value=code;
 quad.style.setProperty('--ratio',ext(code)?'4/3':'1');
 $('viewer').setAttribute('aria-busy','true');$('viewer').dataset.scene=code;
 $('viewer').removeAttribute('data-frame');
 $('loading').hidden=false;$('loading').textContent='장면을 불러오는 중';
 for(const b of [$('play'),$('jump'),seek,$('listen')])b.disabled=true;
 planes.replaceChildren();refs=[];$('touchPick').replaceChildren();
 $('sensorTime').textContent='';$('touchHelp').textContent='';$('peak').textContent='';$('clock').textContent='…';
 ctx.clearRect(0,0,32,24);sound.clearRect(0,0,660,234);dots.getContext('2d').clearRect(0,0,dots.width,dots.height);
 details(code);buttons();
 window.dispatchEvent(new CustomEvent('clipchange',{detail:code}));
 try{
  const d=await dataFor(code);if(request!==token)return;
  file=d;
  seek.max=d.n-1;
  dots.width=1000;dots.height=Math.round(1000*d.height/d.width);
  wanted=opts.at!=null?clamp(opts.at,0,d.n-1):d.focus;
  touchButtons(opts.show);
  vid.onerror=()=>{if(request===token)fail('영상을 불러오지 못했습니다. 장면을 다시 선택해 주세요.')};
  vid.onloadedmetadata=()=>{
   if(request!==token)return;
   if(Math.abs(vid.duration-d.n*d.dt)>.18){fail('영상과 기록의 길이가 다릅니다.');return}
   vid.currentTime=(wanted+.18)*d.dt;
  };
  vid.onloadeddata=()=>{if(request===token&&!vid.seeking)syncSeek()};
  vid.src='media/sync/'+d.video+'?v=3';vid.preload='auto';vid.load();
 }catch(e){if(request===token)fail('기록을 불러오지 못했습니다. 최신 브라우저에서 다시 열어 주세요.')}
}
function syncSeek(){
 if(!file||vid.readyState<2||vid.seeking)return;
 if(!ready){
  if(Math.abs(vid.currentTime/file.dt-wanted)>1.05)return;
  ready=true;$('viewer').setAttribute('aria-busy','false');$('loading').hidden=true;
  for(const b of [$('play'),$('jump'),seek,$('listen')])b.disabled=false;
 }
 paint(Math.floor(vid.currentTime/file.dt+.0001),true);buttons();playNow();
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
$('jump').onclick=()=>{selected=null;go(file.focus)};
seek.oninput=()=>go(+seek.value);
function selectFromPage(k){
 if(!known(k))return;
 if(file&&k===file.code&&ready){selected=null;go(file.focus);return}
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
const raw=query.get('scene')||query.get('case')||'G2';
const key=raw.replace(/^(stock_|m3l_|fitted_)/,'');
const initial=known(key)?key:'G2';
const legacyFitted=raw.startsWith('fitted_');
const at=!legacyFitted&&query.has('tick')&&/^\d+$/.test(query.get('tick'))?Math.floor(+query.get('tick')/(pin(initial)?1:5)):null;
const show=({cells:'grid',pad:'pad',grid:'grid',link:'link',optical:'optical',patch:'optical'})[query.get('touch')];
choose(initial,{auto:!query.has('contact')&&at===null&&!query.has('scene'),at,show});
if(['#patches','#sensors','#sync','#contact'].includes(location.hash))$('streams').scrollIntoView();
if(location.hash==='#install')$('install').open=true;
})();
