/* Playback always uses the archive. Byte counts use the chosen kit profile. */
'use strict';
(()=>{
 const $=id=>document.getElementById(id);
 const examples=window.SensingExamples, replay=window.skillbookReplay;
 const noMotion=matchMedia('(prefers-reduced-motion: reduce)');
 const fmt=n=>n.toLocaleString('ko-KR');
 const choice=(button,value)=>button.setAttribute('aria-pressed',String(value));
 const names={
  look_left:'외부 A',look_right:'외부 B',look_wrist:'손목',measure_depth:'깊이',
  feel_contact:'촉각',sense_heat:'열화상',listen:'소리'
 };
 const menu=$('navToggle');
 function showMenu(open){
  menu.setAttribute('aria-expanded',String(open));menu.textContent=open?'닫기':'메뉴';$('mobileNav').hidden=!open;
 }
 menu.onclick=()=>showMenu($('mobileNav').hidden);
 $('mobileNav').addEventListener('click',()=>showMenu(false));
 document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&!$('mobileNav').hidden){showMenu(false);menu.focus()}
 });
 document.addEventListener('click',e=>{
  if(!$('mobileNav').hidden&&!e.target.closest('header'))showMenu(false);
 });
 matchMedia('(min-width: 801px)').addEventListener?.('change',()=>showMenu(false));
 const cleanClick=e=>e.button===0&&!e.shiftKey&&!e.altKey&&!e.metaKey&&!e.ctrlKey;
 async function copyText(button,value){
  if(!value)return;
  const before=button.dataset.label||button.textContent;
  button.dataset.label=before;
  try{await navigator.clipboard.writeText(value)}
  catch{
   const field=document.createElement('textarea');
   field.value=value;field.style.cssText='position:fixed;top:0;left:0;opacity:0';
   document.body.append(field);field.select();
   let ok=false;
   try{ok=document.execCommand('copy')}catch{}
   field.remove();button.focus({preventScroll:true});
   if(!ok){window.prompt('선택한 내용을 복사하세요.',value);return}
  }
  button.textContent='복사했습니다';
  clearTimeout(button.resetLabel);
  button.resetLabel=setTimeout(()=>button.textContent=before,1800);
 }
 $('copyCommands').onclick=()=>copyText($('copyCommands'),$('commands').textContent);
 $('copyFrame').onclick=()=>{
  const {scene,geometry,sample}=$('viewer').dataset;
  if(!scene||sample==null||$('viewer').getAttribute('aria-busy')==='true')return;
  const target=new URL(document.querySelector('[rel=canonical]').href);
  target.search=new URLSearchParams({scene,geometry:geometry==='m3l'?'stock':geometry,tick:sample});
  target.hash='streams';copyText($('copyFrame'),target.href);
 };
 let code='R93',pack=examples.packets[code];
 const isGrip=()=>code==='R93';
 const filmTitle=()=>isGrip()?'주스 팩 잡기':'따뜻한 그릇 찾기';
 const cells=[...document.querySelectorAll('[data-sense]')];
 const presets=[...document.querySelectorAll('[data-bundle]')];
 const all=pack.channels.map(c=>c.id);
 let picks=new Set(all),custom=new Set(),bundle='A';
 const size=$('liberoSize');
 const total=items=>items.reduce((n,c)=>n+c.bytes,0);
 const upper=total(examples.packets.R93.channels);
 for(const [row,key] of [['mainSize','R93'],['compareSize','R93_128']]){
  const channels=examples.packets[key].channels;
  const imaging=total(channels.filter(c=>c.id.startsWith('look_')||c.id==='measure_depth'));
  const chart=$(row),track=chart.querySelector('.resTrack');
  chart.querySelector('strong').textContent=fmt(total(channels))+' B';
  track.firstElementChild.style.width=100*imaging/upper+'%';
  track.lastElementChild.style.width=100*(total(channels)-imaging)/upper+'%';
 }
 $('pixelEvidence').textContent='총 '+examples.cameraExample.pixels+'픽셀';
 function configure(reset=true){
  pack=examples.packets[isGrip()&&size.value==='128'?'R93_128':code];
  size.hidden=!isGrip();$('heatSize').hidden=isGrip();
  const basis=pack.channels.find(c=>c.id==='measure_depth').shape.slice().reverse().join('×');
  $('shapeHeading').textContent=filmTitle()+' · '+basis+' · 한 동작 뒤';
  document.querySelector('.countLink').href=isGrip()?'#resolution':'#packet';
  $('sizeNote').textContent=isGrip()?'기존 128×128 시연의 RGB를 고화질로 보여 줍니다. 해상도를 고르면 전송량만 바뀝니다.':'그릇 시연의 입력은 384×288입니다. RGB만 고화질로 보여 줍니다.';
  $('byteList').replaceChildren();
  if(reset)custom=new Set(isGrip()?['look_left','feel_contact']:['look_right','sense_heat']);
  for(const c of pack.channels){
  const row=document.createElement('div'),name=document.createElement('span'),size=document.createElement('span');
  name.textContent=names[c.id];size.textContent=fmt(c.bytes)+' B';
  row.append(name,size);row.title=c.shape.join(' × ')+' · '+c.dtype;$('byteList').append(row);
  const btn=cells.find(x=>x.dataset.sense===c.id);
  btn.title=names[c.id]+' · '+c.shape.join(' × ')+' · '+fmt(c.bytes)+' B';
  btn.setAttribute('aria-label',btn.querySelector('span').textContent.trim()+' 받기');
 }
  select(reset?'A':bundle);
 }
 size.onchange=()=>configure(false);
 document.querySelector('.countLink').addEventListener('click',()=>{
  if(!isGrip())$('packet').open=true;
 });
 function select(mode){
  bundle=mode;
  picks=new Set(mode==='A'?all:mode==='B'?pack.fixed:custom);
  for(const c of cells)choice(c,picks.has(c.dataset.sense));
  for(const b of presets)choice(b,mode===b.dataset.bundle);
  const n=pack.channels.reduce((x,y)=>x+(picks.has(y.id)?y.bytes:0),0);
  $('volume').textContent=picks.size+'개 · '+fmt(n)+' B';
  $('volume').dataset.bytes=n;
  $('guide').textContent=mode==='A'?'화면을 눌러 받을 입력을 고르세요.':
    mode==='B'?(isGrip()?'외부 A':'외부 B')+'와 촉각, 열화상, 소리를 받습니다.':
    picks.size?'화면을 눌러 입력을 빼거나 더하세요.':'선택한 입력이 없습니다.';
 }
 for(const b of presets)b.onclick=()=>select(b.dataset.bundle);
 for(const c of cells)c.onclick=()=>{
  custom=new Set(picks);
  if(!custom.delete(c.dataset.sense))custom.add(c.dataset.sense);
  select('E');
 };
 function thermal(canvas,field){
  const ctx=canvas.getContext('2d'),buf=ctx.createImageData(32,24);
  for(let j=0;j<768;j++){
   buf.data.set(replay.temperatures[Math.max(0,Math.min(240,field[j]-140))],j*4);buf.data[j*4+3]=255;
  }
  ctx.putImageData(buf,0,0);
 }
 const bowls=examples.paired,positions=['앞','가운데','뒤'];
 const figures=[...document.querySelectorAll('.sampleBowl figure')];
 function changeBowl(k){
  thermal($('pairedHeat'),bowls.hot[k]);
  for(const b of $('temperatures').children)choice(b,+b.dataset.bowl===k);
  // Preserve the same RGB, down to the last display pixel. Only the
  // explanation on the thermal image follows the chosen warm vessel.
  const host=figures[1],[x,y]=bowls.pixel[k];
  let circle=host.querySelector('i');
  if(!circle){circle=document.createElement('i');circle.setAttribute('aria-hidden','true');host.append(circle)}
  circle.style.left=x*100/32+'%';circle.style.top=y*100/24+'%';
  $('bowlLabel').textContent=positions[k]+' 그릇 '+bowls.roi[k][k].toFixed(2)+' °C';
  $('pairedHeat').setAttribute('aria-label',bowls.roi[k].map((v,j)=>positions[j]+' '+v.toFixed(2)+' °C').join(', '));
 }
 for(const b of $('temperatures').children)b.onclick=()=>changeBowl(+b.dataset.bowl);
 const pulse=examples.pulse;
 function graph(period){
  for(const b of $('rates').children)choice(b,+b.dataset.gap===period);
  const points=pulse.force_N.map((v,i)=>[i,v[pulse.side]]).filter(([i])=>i%(period/2)===0);
  const peak=Math.max(...points.map(([_,v])=>v));
  const svg=$('pulsePlot'),ns='http://www.w3.org/2000/svg';
  const add=(tag,attrs,label)=>{
   const el=document.createElementNS(ns,tag);
   for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
   if(label!=null)el.textContent=label;svg.append(el);
  };
  svg.replaceChildren();
  const x=j=>19+9.64*j,y=v=>144-v*10.1;
  for(const v of [0,5,10])add('line',{x1:18,x2:260,y1:y(v),y2:y(v),stroke:'#d1ddf0','stroke-width':1});
  for(const [i,v] of points){
   if(v>0){
    add('line',{x1:x(i),x2:x(i),y1:y(v),y2:y(0),stroke:'#1b5ce5','stroke-width':3});
    add('text',{x:x(i),y:y(v)-12,'text-anchor':'middle',fill:'#1851c5','font-weight':700},v.toFixed(2)+' N');
   }
   add('circle',{cx:x(i),cy:y(v),r:v>0?5:3.1,fill:v>0?'#1555e7':'#7d9dc7'});
  }
  add('text',{x:17,y:166,fill:'#425b80'},'4.50초');
  add('text',{x:262,y:166,'text-anchor':'end',fill:'#425b80'},'4.55초');
  if(peak===0)add('text',{x:140,y:85,'text-anchor':'middle',fill:'#4a6485'},'모든 표본이 0 N');
  else add('text',{x:259,y:135,'text-anchor':'end',fill:'#597396'},'0 N');
  svg.setAttribute('aria-label',period+' ms 간격으로 읽은 왼쪽 패드 합력. '+(peak?'4.506초에 9.73 N, 4.534초에 10.27 N입니다.':'양 끝을 포함해 모두 0 N입니다.'));
  $('peakLabel').textContent='최대 '+(peak?peak.toFixed(2):'0')+' N';
 }
 for(const b of $('rates').children)b.onclick=()=>graph(+b.dataset.gap);
 changeBowl(0);graph(2);

 // All four views originate from the same decoded video frame. The preview
 // samples the pads at camera time. The inspector retains every 2 ms tick.
 const film=$('film'),grid=$('filmgrid'),toggle=$('filmToggle'),range=$('filmSeek');
 const buttons=[...document.querySelectorAll('[data-shot]')];
 const windows={R93:{start:60,stop:120,at:104,rate:.5},Heat:{start:1,stop:234,at:87,rate:1}};
 const cameras=[['topFrame',0,0],['sideFrame',1,0],['handFrame',0,1],['depthFrame',1,1]]
  .map(([id,x,y])=>[$(id).getContext('2d'),x,y]);
 const pad=$('touchFrame').getContext('2d'),mic=$('soundFrame').getContext('2d');
 let record=null,seen=false,play=!noMotion.matches,version=0,settings=windows.R93;
 let frame=-1,raf=0,callback=null,target=104,attempts=0,starting=false;
 const active=()=>seen&&play&&!document.hidden;
 function drawPads(t){
  const points=record.points, counts=[0,0], arrowsShown=[];
  const byId=new Map();
  for(let j=points.offsets[t];j<points.offsets[t+1];j++)byId.set(points.ids[j],j);
  pad.clearRect(0,0,480,360);
  for(let s=0;s<2;s++){
   let arrows=[];
   for(let i=0;i<77;i++){
    const [u,v]=points.positions[i],x=126+228*s+u*92,y=184-v*92;
    const ix=byId.get(i+s*77),on=ix!=null;
    const fz=on?points.xyz[ix*3+2]:0;
    pad.beginPath();pad.arc(x,y,on?8+Math.min(3,Math.abs(fz)):4.2,0,Math.PI*2);
    pad.fillStyle=on?replay.color(fz):'#40628a';pad.fill();
    if(on){
     counts[s]++;
     const a=points.xyz[ix*3],b=points.xyz[ix*3+1];
     if(Math.hypot(a,b)>1e-5)arrows.push([x,y,a,b,Math.hypot(a,b)]);
    }
   }
   arrowsShown.push(Math.min(3,arrows.length));
   for(const [x,y,a,b,size] of arrows.sort((a,b)=>b[4]-a[4]).slice(0,3)){
    const k=(12+18*Math.tanh(size*1.5))/size;
    replay.arrow(pad,x,y,k*a,-k*b,3.7,9,'#ffffff');
   }
  }
  $('miniForces').dataset.label=record.net.map(net=>net[t].toFixed(1)+' N').join('　');
  Object.assign(pad.canvas.dataset,{tick:t,counts:counts.join(','),arrows:arrowsShown.join(',')});
 }
 function drawSound(end){
  const y=v=>193-120*Math.asinh(v/2100)/Math.asinh(32768/2100);
  mic.clearRect(0,0,480,360);
  mic.strokeStyle='#315172';mic.lineWidth=1.8;mic.beginPath();
  for(let j=1;j<5;j++){mic.moveTo(96*j,60);mic.lineTo(96*j,310)}
  mic.stroke();
  let quiet=true;
  mic.beginPath();mic.moveTo(0,y(0));mic.lineTo(480,y(0));
  mic.lineWidth=3;mic.strokeStyle='#6394c8';mic.stroke();
  mic.beginPath();mic.lineWidth=2.8;mic.strokeStyle='#86d8ff';
  for(let j=Math.max(0,end-250);j<end;j++){
   if(record.wave[2*j]||record.wave[2*j+1])quiet=false;
   const x=(j-end+250+.5)*480/250;
   mic.moveTo(x,y(record.wave[2*j]));mic.lineTo(x,y(record.wave[2*j+1]));
  }
  mic.stroke();$('silent').hidden=!quiet;mic.canvas.dataset.silent=quiet;
 }
 function isCurrent(){return record&&film.currentSrc.split('?')[0].endsWith('/'+record.video)}
 function paint(i){
  if(i===frame||film.seeking||film.readyState<2||!isCurrent()||i<settings.start||i>settings.stop)return;
  const w=film.videoWidth/2,h=film.videoHeight/2;
  for(const [ctx,x,y] of cameras)ctx.drawImage(film,x*w,y*h,w,h,0,0,ctx.canvas.width,ctx.canvas.height);
  thermal($('heatFrame'),record.heat.subarray(768*i,768*(i+1)));
  const tick=i*record.stride;
  drawPads(tick);drawSound(Math.round(i*record.dt*1000));
  frame=i;grid.dataset.frame=i;grid.setAttribute('aria-busy','false');
  const time=(i*record.dt).toFixed(2)+'초';
  range.value=i;range.setAttribute('aria-valuetext',time);
  $('filmTime').textContent=time;
  $('sameTime').href='?scene='+code+'&geometry=compliant&tick='+tick+'#streams';
  toggle.disabled=false;
 }
 function cancel(){
  if(callback!==null)film.cancelVideoFrameCallback(callback);
  callback=null;cancelAnimationFrame(raf);raf=0;
 }
 function advance(i){
  if(film.seeking||target!==null||!active())return;
  if(i>settings.stop){seekTo(settings.start);return}
  paint(i);
 }
 function follow(){
  if(film.paused||film.ended||!active()||!record)return;
  if('requestVideoFrameCallback' in film){
   if(callback===null)callback=film.requestVideoFrameCallback((_,meta)=>{
    callback=null;if(record)advance(Math.round(meta.mediaTime/record.dt));follow();
   });
  }else if(!raf){
   raf=requestAnimationFrame(()=>{raf=0;if(record)advance(Math.floor(film.currentTime/record.dt+.0001));follow()});
  }
 }
 function icon(){
  toggle.textContent=film.paused?'재생':'일시정지';
  toggle.setAttribute('aria-label',filmTitle()+' 미리보기 '+toggle.textContent);
 }
 function sync(){
  if(!active()){film.pause();cancel();icon();return}
  if(!isCurrent()||frame<0||film.seeking||starting||target!==null)return;
  if(!film.paused){follow();return}
  const v=version;starting=true;
  film.play().catch(err=>{if(v===version&&err.name!=='AbortError')play=false}).finally(()=>{
   if(v!==version)return;
   starting=false;icon();if(!active())film.pause();
  });
 }
 function fail(){
  play=false;sync();toggle.disabled=range.disabled=true;
  grid.setAttribute('aria-busy','false');
  $('filmError').hidden=false;
  $('filmError').textContent='이 구간을 불러오지 못했습니다. 확대 보기에서 전체 시연을 열 수 있습니다.';
 }
 $('sameTime').addEventListener('click',e=>{
  if(!cleanClick(e)||frame<1||!record)return;
  e.preventDefault();const t=frame*record.stride;
  play=false;sync();replay.openFrame(code,t);
 });
 // Setting currentTime at loadedmetadata can be discarded by WebKit.
 // Seek only after a decoded frame, then check that the target was reached.
 function seekTo(i){target=i;attempts=0;if(!film.seeking)seekReady()}
 function seekReady(){
  if(!isCurrent()||film.seeking||film.readyState<2)return;
  const actual=Math.min(record.n-1,Math.floor(film.currentTime/record.dt+.0001));
  if(target!==null&&target!==actual){
   if(++attempts>3)return fail();
   film.currentTime=(target+.1)*record.dt;
   return;
  }
  target=null;range.disabled=false;
  paint(actual);sync();
 }
 film.addEventListener('error',()=>{
  if(!record||!film.error)return;
  if(film.getAttribute('src')?.startsWith('media/hd/')){
   cancel();target=frame<0?settings.at:frame;frame=-1;attempts=0;
   film.src='media/replay/'+record.video+'?v=53';film.load();
  }else fail();
 });
 film.addEventListener('playing',()=>{follow();icon()});
 film.addEventListener('pause',()=>{cancel();icon()});
 film.addEventListener('ended',()=>{cancel();if(active())seekTo(settings.start)});
 film.addEventListener('loadedmetadata',()=>{
  if(!isCurrent())return;
  const w=film.videoWidth/2,h=film.videoHeight/2;
  if(w*record.height!==h*record.width||w<record.width||h<record.height||
     Math.abs(film.duration-record.n*record.dt)>.1||settings.stop>=record.n)return fail();
  for(const [ctx,x,y] of cameras){
   // The depth tile carries only the native samples, while RGB gets the
   // full backing resolution of the presentation rendering.
   ctx.canvas.width=x&&y?record.width:w;ctx.canvas.height=x&&y?record.height:h;
   ctx.imageSmoothingEnabled=!(x&&y);
  }
  film.playbackRate=settings.rate;
 });
 film.addEventListener('seeked',seekReady);
 film.addEventListener('loadeddata',seekReady);
 range.oninput=()=>{
  if(!record)return;
  play=false;sync();seekTo(+range.value);
 };
 toggle.onclick=()=>{
  play=film.paused;
  if(film.ended&&play)seekTo(settings.start);
  sync();
 };
 let loading=false;
 function prepare(k){
  const v=++version;code=k;settings=windows[k];
  cancel();film.pause();frame=-1;record=null;target=settings.at;attempts=0;
  loading=starting=false;toggle.disabled=range.disabled=true;
  $('filmError').hidden=true;$('filmTime').textContent='–.––초';
  grid.dataset.code=k;grid.setAttribute('aria-busy','true');delete grid.dataset.frame;
  for(const btn of buttons)choice(btn,btn.dataset.shot===code);
  range.min=settings.start;range.max=settings.stop;range.value=settings.at;range.removeAttribute('aria-valuetext');
  $('filmCaption').textContent=isGrip()?'LIBERO · 주스 팩 들기 · 3.00–6.00초 · 0.5배속':'온도 대조 · 가장 따뜻한 그릇을 접시로 옮기기 · 1배속';
  $('gripAt').hidden=!isGrip();
  $('sameTime').href='?scene='+code+'&geometry=compliant&tick='+settings.at*25+'#streams';
  for(const c of cells){
   const img=c.querySelector('.standin'),name=c.dataset.sense;
   if(img){
    const part={look_right:'b',look_left:'a',look_wrist:'w'}[name];
    img.src='figures/'+code+'-'+part+'.webp';
   }
   if(name==='look_left')c.querySelector('span i').textContent=isGrip()?'사선':'위쪽';
   if(name==='look_right')c.querySelector('span i').textContent=isGrip()?'왼쪽 위':'사선';
  }
  configure();icon();
  if(seen)load(v);
 }
 async function load(v){
  if(loading)return;
  loading=true;
  try{
   const data=await replay.dataFor('live_'+code);
   if(v!==version)return;
   record=data;
   film.muted=true;film.preload='auto';
   film.src='media/hd/'+record.video+'?v=531';film.load();
  }catch{if(v===version)fail()}
 }
 for(const b of buttons)b.onclick=()=>{
  if(b.dataset.shot!==code||!$('filmError').hidden)prepare(b.dataset.shot);
 };
 prepare('R93');
 new IntersectionObserver(([e])=>{
  seen=e.isIntersecting;
  if(seen)load(version);
  sync();
 },{threshold:0}).observe(grid);
 noMotion.addEventListener?.('change',e=>{if(e.matches){play=false;sync()}});
 document.addEventListener('visibilitychange',sync);
})();
