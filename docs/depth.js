/* Inspect the selected capture without starting simulation or estimating depth from video colours. */
'use strict';
(()=>{
const $=id=>document.getElementById(id);
let query=new URLSearchParams(location.search);
const width=384,height=288;
const bound=(v,hi)=>Math.min(hi,Math.max(0,Math.round(v)));
const videoRate=20;
const palette=Uint8Array.from(atob(window.wristPalette),c=>c.charCodeAt(0));
const ctx=$('map').getContext('2d',{alpha:false});
const rgb=ctx.createImageData(width,height);
const views=[$('rgb'),$('distance')];
const marker=[...document.querySelectorAll('.mark')];
const cache=new Map();
let scene=query.get('scene')==='lab'?'lab':'Heat';
let geometry=['stock','fitted'].includes(query.get('geometry'))?query.get('geometry'):'compliant';
let threshold=[70,195].includes(+query.get('min'))?+query.get('min'):40;
let episode,video,mm,frame=0,x=192,y=144,revision=0,drawID=0,pending=0,delay;
function number(k,max){
 const s=query.get(k);
 return s!=null&&/^\d{1,5}$/.test(s)?bound(+s,max):null;
}
function segment(id,key,value){
 for(const b of $(id).querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset[key]===String(value)));
}
function swatch(){
 const context=$('key').getContext('2d');
 const d=ctx.createImageData(241,10);
 for(let i=0;i<241;i++){
  const z=Math.round(40*Math.pow(50,i/240));
  for(let j=0;j<10;j++){
   const start=(241*j+i)*4;
   d.data.set(palette.subarray(z*3,z*3+3),start);
   d.data[start+3]=255;
  }
 }
 context.putImageData(d,0,0);
}
function baseName(s,g){return (g==='compliant'?'':g+'_')+s}
window.wristPixels=data=>{
 const k=baseName(data.scene,data.geometry),entry=cache.get(k);
 if(!entry)return;
 if(data.count!==(data.scene==='Heat'?235:515)||data.frames.length!==data.count||data.poses.length!==3){
  entry.reject(new Error('기록 길이가 맞지 않습니다.'));
 }else entry.resolve(data);
};
function loadData(name){
 if(cache.has(name))return cache.get(name).promise;
 const entry={};
 entry.promise=new Promise((resolve,reject)=>Object.assign(entry,{resolve,reject}));
 cache.set(name,entry);
 const s=document.createElement('script');
 s.src='data/depth/'+name+'.js?v=53';
 s.onerror=()=>{cache.delete(name);s.remove();entry.reject(new Error('깊이 기록을 열 수 없습니다.'))};
 s.onload=()=>s.remove();
 document.head.append(s);
 return entry.promise;
}
function waitFor(v,event){
 return new Promise((resolve,reject)=>{
  const clear=()=>{v.removeEventListener(event,ok);v.removeEventListener('error',bad);v.removeEventListener('emptied',bad)};
  const ok=()=>{clear();resolve()};
  const bad=()=>{clear();reject(new Error('영상을 열 수 없습니다.'))};
  v.addEventListener(event,ok);v.addEventListener('error',bad);v.addEventListener('emptied',bad);
 });
}
function err(e){
 console.error(e);$('images').setAttribute('aria-busy','false');
 $('curtain').hidden=false;$('curtain').textContent='기록을 열지 못했습니다. 새로고침해 주세요.';
 $('value').textContent='—';
}
async function pixels(encoded){
 const z=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
 const stream=new Blob([z]).stream().pipeThrough(new DecompressionStream('gzip'));
 const bytes=new Uint8Array(await new Response(stream).arrayBuffer());
 if(bytes.length!==2*width*height)throw new Error('픽셀 수가 맞지 않습니다.');
 const source=new Uint16Array(width*height);
 for(let k=0;k<source.length;k++)source[k]=bytes[2*k]|(bytes[2*k+1]<<8);
 return source;
}
// Two high bits are decisions made before rounding, not estimated from integer mm.
function valid(value){
 return threshold===40?(value&0x3fff)>0:!!(value&(threshold===70?0x4000:0x8000));
}
function locate(){
 if(!mm)return;
 for(const node of marker){
  node.hidden=false;
  node.style.left=((x+.5)/width*100)+'%';node.style.top=((y+.5)/height*100)+'%';
 }
 const value=mm[y*width+x];
 $('value').toggleAttribute('data-empty',!valid(value));
 $('value').textContent=valid(value)?(value&0x3fff)+' mm':'측정 범위 밖';
 $('position').textContent='선택한 점 ('+x+', '+y+')';
}
function paint(){
 segment('limits','limit',threshold);
 if(!mm)return;
 let seen=0;
 for(let j=0;j<mm.length;j++){
  const raw=mm[j],ok=valid(raw);
  if(ok)seen++;
  const k=ok?(raw&0x3fff)*3:0,p=j*4;
  rgb.data[p]=palette[k];rgb.data[p+1]=palette[k+1];rgb.data[p+2]=palette[k+2];rgb.data[p+3]=255;
 }
 ctx.putImageData(rgb,0,0);
 const pct=seen===0||seen===mm.length?String(seen?100:0):(seen*100/mm.length).toFixed(1);
 $('coverage').textContent='유효 '+pct+'%';
 $('coverage').title=seen.toLocaleString('ko-KR')+' / 110,592 픽셀';
 $('stamp').textContent=(frame/videoRate).toFixed(2)+'초';
 $('hint').textContent=seen===0?'모든 표면이 '+threshold+' mm보다 가깝습니다. 40 mm를 누르면 같은 장면의 깊이가 보입니다.':
   threshold!==40?'검은 부분은 최소 거리보다 가깝습니다. 점을 짚고 최소 거리를 바꿔 보세요.':
   frame===287&&scene==='lab'&&geometry==='compliant'?'버튼을 누르는 동안 시료는 손목 화면에서 보이지 않습니다.':
   '두 화면 중 한 곳을 짚어 보세요. 방향키로 한 픽셀씩 옮길 수 있습니다.';
 $('images').dataset.valid=String(seen);
 locate();
}
function syncFrame(i){
 const time=(i+.35)/videoRate;
 if(!video.seeking&&video.readyState>=2&&Math.abs(video.currentTime-time)<.0005)return Promise.resolve();
 const ready=waitFor(video,'seeked');
 video.currentTime=time;
 return ready;
}
function requestFrame(i,point){
 if(!episode)return;
 if(point&&mm&&i===frame&&$('images').getAttribute('aria-busy')==='false'){
  [x,y]=point;locate();return;
 }
 const id=++drawID;
 frame=bound(i,episode.count-1);
 if(point){[x,y]=point}
 $('seek').value=frame;
 $('seek').setAttribute('aria-valuetext',(frame/videoRate).toFixed(2)+'초');
 $('back').disabled=frame===0;$('forward').disabled=frame===episode.count-1;

 segment('poses','index',frame);
 $('images').setAttribute('aria-busy','true');
 clearTimeout(delay);
 delay=setTimeout(()=>{if(id===drawID)$('curtain').hidden=false},140);
 cancelAnimationFrame(pending);
 pending=requestAnimationFrame(async()=>{
  if(id!==drawID)return;
  try{
   const [captured]=await Promise.all([pixels(episode.frames[frame]),syncFrame(frame)]);
   if(id!==drawID)return;
   if(video.seeking||Math.floor(video.currentTime*videoRate)!==frame)throw new Error('손목 영상 시각이 맞지 않습니다.');
   mm=captured;paint();
   $('return').href='index.html?scene='+scene+'&geometry='+geometry+'&tick='+frame*(geometry==='compliant'?25:5)+'#streams';
   $('images').dataset.frame=String(frame);
   $('images').setAttribute('aria-busy','false');
   $('curtain').hidden=true;
   clearTimeout(delay);
  }catch(e){if(id===drawID)err(e)}
 });
}
async function open(first,carry=false){
 const previous=carry?[frame,x,y]:null;
 const id=++revision;
 drawID++;episode=null;mm=null;
 cancelAnimationFrame(pending);clearTimeout(delay);
 $('images').setAttribute('aria-busy','true');
 $('curtain').textContent='두 화면을 맞추고 있습니다';$('curtain').hidden=false;
 $('poses').replaceChildren();$('images').removeAttribute('data-frame');
 $('coverage').textContent='';$('stamp').textContent='';$('value').textContent='—';$('position').textContent='선택한 지점';
 for(const el of marker)el.hidden=true;
 segment('scenes','scene',scene);segment('limits','limit',threshold);
 $('geometry').value=geometry;$('seek').disabled=true;$('back').disabled=true;$('forward').disabled=true;
 if(video){video.removeAttribute('src');video.load()}
 const name=baseName(scene,geometry);
 const v=document.createElement('video');
 v.playsInline=true;v.muted=true;v.preload='auto';v.setAttribute('aria-label','손목 RGB 영상');
 $('slot').replaceChildren(v);video=v;
 const metadata=waitFor(v,'loadedmetadata');
 v.src=geometry==='compliant'?'media/replay/'+scene+'.mp4?v=53':'media/sync/'+name+'.mp4?v=53';
 try{
  const [data]=await Promise.all([loadData(name),metadata]);
  if(id!==revision)return;
  if(data.scene!==scene||data.geometry!==geometry||v.videoWidth!==width*2||v.videoHeight!==height*2||
     Math.abs(v.duration-data.count/videoRate)>.05)throw new Error('카메라 기록이 맞지 않습니다.');
  episode=data;
  $('seek').max=data.count-1;$('seek').disabled=false;
  for(const [n,label,u,w] of data.poses){
   const b=document.createElement('button');b.type='button';b.textContent=label;b.dataset.index=n;
   b.addEventListener('click',()=>requestFrame(n,[u,w]));$('poses').append(b);
  }
  const initial=first?number('frame',data.count-1):previous?.[0];
  const original=data.poses.find(p=>p[0]===initial) || data.poses[scene==='lab'?1:0];
  const u=first?number('x',width-1):previous?.[1],w=first?number('y',height-1):previous?.[2];
  requestFrame(initial??original[0],[u??original[2],w??original[3]]);
 }catch(e){if(id===revision)err(e)}
}
for(const b of $('scenes').children)b.addEventListener('click',()=>{
 if(scene===b.dataset.scene&&episode)return;
 scene=b.dataset.scene;open(false);
});
$('geometry').addEventListener('change',()=>{geometry=$('geometry').value;open(false,true)});
for(const b of $('limits').children)b.addEventListener('click',()=>{threshold=+b.dataset.limit;paint()});
$('back').addEventListener('click',()=>requestFrame(frame-1));
$('forward').addEventListener('click',()=>requestFrame(frame+1));
$('seek').addEventListener('input',()=>requestFrame(+$('seek').value));
for(const view of views){
 function place(e){
  const r=view.getBoundingClientRect();
  x=bound((e.clientX-r.left)/r.width*width-.5,width-1);
  y=bound((e.clientY-r.top)/r.height*height-.5,height-1);
  locate();
 }
 view.addEventListener('click',place);
 view.addEventListener('pointermove',e=>{if(e.buttons===1&&e.pointerType!=='touch')place(e)});
 view.addEventListener('keydown',e=>{
  const delta={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
  if(!delta)return;
  e.preventDefault();x=bound(x+delta[0],width-1);y=bound(y+delta[1],height-1);locate();
 });
}
// A shared example may already have the same query and differ only by hash.
// In that case native fragment navigation alone would leave the old frame shown.
$('edgeLink').addEventListener('click',e=>{
 if(e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
 e.preventDefault();
 const address=new URL($('edgeLink').href);
 query=address.searchParams;
 const next=query.get('scene');
 const ready=episode&&scene===next&&geometry==='compliant';
 scene=next;geometry='compliant';threshold=40;
 if(ready){
  paint();
  requestFrame(number('frame',episode.count-1),[number('x',width-1),number('y',height-1)]);
 }else open(true);
 try{history.replaceState(null,'',address.href)}catch{/* File URL, keep the current address. */}
 $('rgb').focus({preventScroll:true});
 $('inspect').scrollIntoView({block:'start'});
});
swatch();open(true);
})();
