/* Diagnostic samples only. The main viewer always reads the complete sensor stream. */
'use strict';
(()=>{
 const $=id=>document.getElementById(id);
 const cases=window.wristCases;
 const group=$('example');
 const lut=Uint8Array.from(atob(window.wristPalette),c=>c.charCodeAt(0));
 const count=cases.length;
 let selected=0;
 function draw(id,src,depth){
  const ctx=$(id).getContext('2d');
  const frame=ctx.createImageData(13,13);
  const bytes=Uint8Array.from(atob(src),c=>c.charCodeAt(0));
  if(bytes.length!==169*(depth?2:3))throw Error('확대할 영역의 크기가 맞지 않습니다.');
  for(let i=0;i<169;i++){
   const k=depth?bytes[i*2]+256*bytes[i*2+1]:i;
   const table=depth?lut:bytes;
   frame.data.set(table.subarray(k*3,k*3+3),4*i);
   frame.data[4*i+3]=255;
  }
  ctx.putImageData(frame,0,0);
 }
 function show(n,update){
  selected=(n+count)%count;
  const c=cases[selected];
  const query=new URLSearchParams({scene:c.scene,frame:c.frame,x:c.x,y:c.y});
  group.value=String(selected);
  $('caseNo').textContent=String(selected+1).padStart(2,'0')+' / '+count;
  $('edgeLink').href='?'+query+'#inspect';
  $('edgeTime').textContent=(c.frame/20).toFixed(2)+'초';
  $('edgeOldZ').textContent=c.previous_mm+' mm';
  $('edgeNowZ').textContent=c.current_mm+' mm';
  $('edgeRef').textContent=c.ray_mm.toFixed(3)+' mm';
  const delta=k=>Math.abs(c[k]-c.ray_mm).toFixed(2);
  $('edgeDiff').textContent=delta('previous_mm')+' → '+delta('current_mm')+' mm';
  $('caseCause').textContent=(c.cause==='backface'?'얇은 면의 뒷면 누락':'물체의 윤곽 처리')+'　·　('+c.x+', '+c.y+')';
  $('caseWhy').textContent=c.why;
  draw('edgeRGB',c.wrist,false);draw('edgeOld',c.prior,true);draw('edgeNow',c.now,true);
  $('edgeDemo').dataset.case=String(selected);
  if(update){
   // Keep the comparison address shareable. The main viewer accepts the same coordinates.
   try{history.replaceState(null,'','?'+query+'#edges')}catch{/* Local files can restrict pushState. */}
  }
 }
 for(const [label,selection] of [['처음 확인한 8개 지점','grid'],['전체 검사에서 찾은 2개 지점','full_max']]){
  const items=document.createElement('optgroup');
  items.label=label;
  cases.forEach((c,i)=>{
   if(c.selection!==selection)return;
   const tag=c.scene==='Heat'?'그릇':'실험대';
   items.append(new Option(tag+' · '+c.title,i));
  });
  group.append(items);
 }
 $('prevCase').addEventListener('click',()=>show(selected-1,true));
 $('nextCase').addEventListener('click',()=>show(selected+1,true));
 group.addEventListener('change',()=>show(+group.value,true));
 const q=new URLSearchParams(location.search);
 const initial=cases.findIndex(c=>q.get('scene')===c.scene&&q.get('frame')===String(c.frame)
   &&q.get('x')===String(c.x)&&q.get('y')===String(c.y));
 show(initial<0?0:initial,false);
})();
