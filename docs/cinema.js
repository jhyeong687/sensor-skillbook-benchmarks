'use strict';
(()=>{
 function follow(v,fn,hz=20){
  let frame=-1,scheduled=false;
  function paint(t){const i=Math.floor(t*hz+1e-5);if(i!==frame){fn(i,t);frame=i}}
  function next(){
   if(scheduled||v.paused||v.ended||document.hidden)return;
   scheduled=true;
   if(v.requestVideoFrameCallback)v.requestVideoFrameCallback((_,meta)=>{scheduled=false;paint(meta.mediaTime);next()});
   else requestAnimationFrame(()=>{scheduled=false;paint(v.currentTime);next()})
  }
  ['play','playing','loadeddata','seeked','pause','timeupdate'].forEach(event=>v.addEventListener(event,()=>{if(v.readyState>=2)paint(v.currentTime);next()}));
  document.addEventListener('visibilitychange',next);
  if(v.readyState>=2)paint(v.currentTime);
  next()
 }
 function sync(a,b){
   function adjust(){if(a.readyState<2||b.readyState<2||b.seeking||a.seeking||a.paused||b.paused)return;
    if(Math.abs(a.currentTime-b.currentTime)>.06)b.currentTime=Math.min(a.currentTime,b.duration-.001)
   }
   ['timeupdate','playing','seeked'].forEach(e=>a.addEventListener(e,adjust));b.addEventListener('playing',adjust)
 }
 sync($('originalTrace'),$('sensorTrace'));
 const movie=$('rawCompare'),area=$('wipe'),slide=$('splitCompare'),canvas=$('studioHalf'),c=canvas.getContext('2d');
 function draw(n,t){
   if(movie.readyState<2||!movie.videoWidth)return;
   const w=movie.videoWidth/2,h=movie.videoHeight;
   c.drawImage(movie,w,0,w,h,0,0,960,540);
   area.classList.add('ready');
   $('compareTime').textContent=(n/20).toFixed(2)+' s';
 }
 follow(movie,draw);
 const status=()=>{$('comparePlay').textContent=movie.paused?'▶ 재생':'Ⅱ 멈추기'};
 ['pause','playing','ended'].forEach(e=>movie.addEventListener(e,status));status();
 function splitAt(){
  area.style.setProperty('--split',slide.value+'%');area.classList.toggle('hideLeft',+slide.value<20);area.classList.toggle('hideRight',+slide.value>80);
  slide.setAttribute('aria-valuetext','무조코 '+slide.value+'%, 블렌더 '+(100-slide.value)+'%')
 }
 slide.addEventListener('input',splitAt);splitAt();
 // Start each longer annotated example once as it enters view. Never unmute on the viewer's behalf.
 const players=[$('assayVideo'),$('contactMovie'),$('bowlMovie')];
 const seen=new WeakSet(),resume=new WeakSet(),auto=new WeakSet();
 const motion=window.matchMedia('(prefers-reduced-motion: reduce)');
 function playAuto(v){
  if(document.hidden||motion.matches||$('reelsToggle').getAttribute('aria-pressed')!=='true')return;
  if(!v.muted)return;
  auto.add(v);v.play().catch(()=>{auto.delete(v)})
 }
 const playerIO=new IntersectionObserver(rows=>{for(const {target:v,isIntersecting:ok,intersectionRatio:p} of rows){
   if(ok&&p>=.45&&(!seen.has(v)||resume.has(v))){resume.delete(v);seen.add(v);if(v.paused)playAuto(v)}
   if(!ok&&!v.paused&&auto.has(v)&&v.muted){resume.add(v);v.pause()}
 }},{threshold:[0,.45]});
 for(const v of players){
  v.addEventListener('pointerdown',()=>{auto.delete(v);resume.delete(v);seen.add(v)});
  v.addEventListener('keydown',()=>{auto.delete(v);resume.delete(v);seen.add(v)});
  playerIO.observe(v)
 }
 $('reelsToggle').addEventListener('click',()=>{
  if($('reelsToggle').getAttribute('aria-pressed')==='false')players.forEach(v=>{if(auto.has(v)){resume.add(v);v.pause()}})
  else players.forEach(v=>{let r=v.getBoundingClientRect();if(r.bottom>0&&r.top<innerHeight&&resume.has(v)){resume.delete(v);playAuto(v)}})
 });
})();

