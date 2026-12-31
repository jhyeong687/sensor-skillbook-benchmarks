'use strict';
/* Fixed-scale, signed pad signals. The renderer never synthesizes a measurement.
   Every value comes from a stored array. Only the projected glyph sizes are compressed. */
const SkillForce=(()=>{
 const stops=[0,.001,.01,.05,.1,.5,1,2,5,10,20,40,100];
 const tint=['#335068','#3d75aa','#389cd2','#22c8dd','#27dbbb','#87eaa2','#e2f980','#ffe068','#ffad41','#ff7549','#ff4568','#fc3499','#fa98dd'];
 const rgb=tint.map(s=>[1,3,5].map(j=>parseInt(s.slice(j,j+2),16)));
 const shapes=new WeakMap(),mouse=new WeakMap();
 function color(x){
  if(x<0)return gradient([[137,113,220],[224,152,255]],Math.log1p(Math.min(-x,100)*10)/Math.log1p(1000));
  if(x===0)return tint[0];
  let j=1;while(j<stops.length-1&&x>stops[j])j++;
  const k=fit((x-stops[j-1])/(stops[j]-stops[j-1]),0,1);
  return gradient([rgb[j-1],rgb[j]],k)
 }
 function legend(el){
  el.style.gridTemplateColumns="repeat("+stops.length+",minmax(0,1fr))";
  el.innerHTML=stops.map((a,i)=>'<span><i style="background:'+tint[i]+'"></i>'+(i===stops.length-1?'≥':'')+String(a).replace(/^0\./,'.')+'</span>').join('');
 }
 function display(n,digits=2){
  if(!Number.isFinite(n))return '—';
  if(n===0)return '0.'+'0'.repeat(digits);
  const q=Math.abs(n);
  return (n<0?'−':'')+(q<.001?q.toExponential(1):q<.01?q.toFixed(3):q.toFixed(digits))
 }
 function stats(a,side){
  const n=a.length/6,off=n*3*side;
  let x=0,y=0,z=0,count=0,top=-1,peak=0,maxZ=0;
  for(let i=0;i<n;i++){
   const j=off+i*3,u=a[j],v=a[j+1],f=a[j+2],norm=u*u+v*v+f*f;
   x+=u;y+=v;z+=f;
   if(norm>0)count++;
   if(norm>peak){top=i;peak=norm}
   maxZ=Math.max(maxZ,f);
  }
  return {x,y,z,top,count,maxZ,peak:Math.sqrt(peak),shear:Math.hypot(x,y),mag:Math.hypot(x,y,z)}
 }
 function connect(sites){
  if(shapes.has(sites))return shapes.get(sites);
  const lines=[];
  for(let i=0;i<sites.length;i++){
   const [u,v]=sites[i];
   for(let j=i+1;j<sites.length;j++){
    const dx=Math.abs(u-sites[j][0]),dy=Math.abs(v-sites[j][1]);
    if(dx<.01&&dy<.38||dx>.20&&dx<.31&&dy<.195)lines.push([i,j]);
   }
  }
  shapes.set(sites,lines);return lines
 }
 function line(g,x,y,u,v,col,w){g.beginPath();g.moveTo(x,y);g.lineTo(u,v);g.lineWidth=w;g.strokeStyle=col;g.stroke()}
 function dot(g,x,y,r,col,border,width=1){
  g.beginPath();g.arc(x,y,r,0,Math.PI*2);
  if(col){g.fillStyle=col;g.fill()}
  if(border){g.lineWidth=width;g.strokeStyle=border;g.stroke()}
 }
 function arrow(g,x,y,a,b,col,weight=3,cap=12,outline='#081929'){
  const len=Math.hypot(a-x,b-y);if(len<1)return;
  const ax=(a-x)/len,ay=(b-y)/len,part=Math.min(cap,len*.37);
  g.save();g.lineCap='round';g.lineJoin='round';
  g.beginPath();g.moveTo(x,y);g.lineTo(a,b);
  g.moveTo(a-ax*part-ay*part*.6,b-ay*part+ax*part*.6);g.lineTo(a,b);g.lineTo(a-ax*part+ay*part*.6,b-ay*part-ax*part*.6);
  g.strokeStyle=outline;g.lineWidth=weight*2.1;g.stroke();
  g.strokeStyle=col;g.lineWidth=weight;g.stroke();g.restore()
 }
 function draw(cv,a,side,{sites,kind='skill',axis='n',oblique=true,vectors=true,selected=-1,pin=false,hits=[],status=0,yaw=30,keys=true}={}){
  const g=cv.getContext('2d'),n=a.length/6,offset=side*3*n;
  const skill=kind==='skill',physical=pin&&kind!=='native';
  const tilt=(oblique?21:0)*Math.PI/180,pan=(oblique?yaw:0)*Math.PI/180;
  const ct=Math.cos(tilt),st=Math.sin(tilt),cp=Math.cos(pan),sp=Math.sin(pan);
  const sx=physical?.022/.0375:1,sy=1;
  const proj=(x,y,z)=>[cp*x+sp*z,-ct*y+st*(cp*z-sp*x)];
  const scale=oblique?160:183;
  const place=(u,v)=>{let [x,y]=proj(u*sx,v*sy,0);return [256+scale*x,252+scale*y]};
  const normal=axis==='n',gridflip=physical?-1:1;
  const coords=skill?sites.map(([x,y])=>place(x,y)):Array.from({length:n},(_,i)=>place(((i%32)+.5)/16-1,gridflip*((Math.floor(i/32)+.5)/16-1)));
  mouse.set(cv,coords);
  const stat=stats(a,side);
  g.save();g.setTransform(cv.width/512,0,0,cv.height/512,0,0);
  const bg=g.createLinearGradient(0,0,507,512);
  bg.addColorStop(0,'#132f48');bg.addColorStop(1,'#07192c');
  g.fillStyle=bg;g.fillRect(0,0,512,512);
  g.lineCap='round';g.lineJoin='round';
  const rim=(z=0)=>{let q=skill?1.06:1;
   g.beginPath();
   [[-q,-q],[q,-q],[q,q],[-q,q]].forEach(([u,v],i)=>{
    const [x,y]=place(u,v);if(i===0)g.moveTo(x+z,y+z);else g.lineTo(x+z,y+z)
   });g.closePath()
  };
  if(oblique){rim(9);g.fillStyle='#152e45';g.fill();g.strokeStyle='#45657d';g.lineWidth=8;g.stroke()}
  rim();g.strokeStyle='#527089';g.lineWidth=skill?8:4;g.stroke();g.fillStyle='#11273c';g.fill();
  if(skill){
   g.beginPath();for(const [i,j] of connect(sites)){g.moveTo(...coords[i]);g.lineTo(...coords[j])}
   g.strokeStyle='#29475e';g.lineWidth=1.6;g.stroke()
  }
  const arrows=[],active=[];
  if(!skill){
   g.save();const vx=proj(sx,0,0),vy=proj(0,sy,0);
   const rr=scale/16;
   g.transform(rr*vx[0],rr*vx[1],rr*vy[0]*gridflip,rr*vy[1]*gridflip,256,252);
   g.fillStyle='#1d384e';g.fillRect(-16,-16,32,32);
   g.fillStyle='#142c41';
   for(let k=0;k<1024;k++)g.fillRect(k%32-15.965,(k>>5)-15.965,.93,.93);
   g.restore()
  }
  for(let i=0;i<n;i++){
   const [x,y]=coords[i],j=offset+i*3,u=a[j],v=a[j+1],z=a[j+2],shear=Math.hypot(u,v);
   const mag=Math.hypot(u,v,z),f=normal?z:shear;
   if(mag===0){if(skill)dot(g,x,y,5.4,'#38546b','#5b7d98',1.3);continue}
   const r=7.4+(pin?3.9:6.0)*Math.min(1,Math.log1p(Math.abs(f)*4)/Math.log1p(80));
   const c=color(f);
   if(skill)dot(g,x,y,r,c,'#eafaff',1.35);
   else{
    const vx=proj(sx,0,0),vy=proj(0,sy,0),rr=scale/16;
    g.save();g.transform(rr*vx[0],rr*vx[1],rr*vy[0],rr*vy[1],x,y);
    g.fillStyle=c;g.fillRect(-.5,-.5,1.014,1.014);g.restore();
   }
   active.push(i);
   const size=oblique?mag:shear;
   if(!vectors||!size)continue;
   const factor=80*Math.min(1,Math.asinh(size/.16)/Math.asinh(20/.16))/size;
   const [dx,dy]=proj(factor*u,factor*v,oblique?factor*z:0);
   if(Math.hypot(dx,dy)>3)arrows.push({i,x,y,dx,dy,mag:size});
  }
  if(hits.length)for(const [a,b,linked] of hits){
   const [x,y]=place(a,b),r=linked?7:5;
   for(const [width,col] of [[6,'#0c1a35'],[3,linked?'#fff985':'#fff']]){
    line(g,x-r,y,x+r,y,col,width);line(g,x,y-r,x,y+r,col,width)
   }
  }
  // Spatial thinning of dense grids affects arrow glyphs only, never values or colours.
  arrows.sort((a,b)=>a.i===selected?-1:b.i===selected?1:b.mag-a.mag);
  const shown=[];
  for(const a of arrows){
   if(shown.some(b=>Math.hypot(a.x-b.x,a.y-b.y)<(!skill?42:pin?42:28)))continue;
   shown.push(a)
  }
  for(const {x,y,dx,dy,i} of shown.reverse()){
   const offset=skill?Math.min(.35,10/Math.hypot(dx,dy)):0;
   arrow(g,x+offset*dx,y+offset*dy,x+dx,y+dy,i===selected?'#fffaaf':side?'#ffecd8':'#e0f5ff',i===selected?5.7:4.5,12)
  }
  // Strong colours remain visible at the origins, even where vectors overlap.
  if(skill&&vectors)for(const i of active){
   const j=offset+3*i;
   const f=normal?a[j+2]:Math.hypot(a[j],a[j+1]);
   const r=7.4+(pin?3.9:6.0)*Math.min(1,Math.log1p(Math.abs(f)*4)/Math.log1p(80));
   dot(g,...coords[i],Math.max(6,r-1.4),color(f))
  }
  if(selected>=0&&coords[selected]&&!status){
   const [x,y]=coords[selected];
   dot(g,x,y,skill?16:11,null,'#061b31',6);dot(g,x,y,skill?16:11,null,'#ffffbc',3.3)
  }
  if(keys){
   g.font='600 21px ui-monospace, monospace';g.fillStyle='#b6cee6';g.textAlign='left';
   g.fillText(kind==='native'?'각도':(skill?'77':'32×32')+(physical?' · M3L':''),18,32);
   g.textAlign='right';g.fillText(oblique?'3D':'XY',494,32);
   if(kind!=='native'){
    const x0=58,y0=454;
    for(const [x,y,z,label,c] of [[1,0,0,'x','#b0d7ff'],[0,1,0,'y','#82eee3'],[0,0,1,'z','#ffd081']]){
     if(z&&!oblique)continue;
     const [u,v]=proj(x,y,z);
     arrow(g,x0,y0,x0+u*39,y0+v*39,c,2.7,7);g.fillStyle=c;g.textAlign='center';g.fillText(label,x0+u*61,y0+v*61+6)
    }
   }
   g.textAlign='right';g.fillStyle='#bed5eb';g.fillText(status?'—':stat.count+' / '+n,492,491);
  }
  if(status||!stat.count){
   g.font='600 24px -apple-system,sans-serif';g.textAlign='center';
   let txt=status===1?'접촉면 확인 불가':status===2?'자체 접촉 제외':status===3?'면 계산 불러오는 중':'패드 힘 0 N';
   const w=g.measureText(txt).width+42;
   g.fillStyle='#081e36ed';g.fillRect(256-w/2,230,w,51);g.fillStyle='#e4ecf7';g.fillText(txt,256,263);
  }
  g.restore();
  cv.dataset.peak=String(stat.peak);cv.dataset.active=String(stat.count);cv.dataset.arrows=String(shown.length);cv.dataset.kind=kind;
  return stat
 }
 function at(cv,ev){
  const coords=mouse.get(cv);if(!coords)return -1;
  const box=cv.getBoundingClientRect(),x=512*(ev.clientX-box.left)/box.width,y=512*(ev.clientY-box.top)/box.height;
  let best=-1,dist=coords.length===77?36:20;
  coords.forEach(([a,b],i)=>{const u=Math.hypot(a-x,b-y);if(u<dist){best=i;dist=u}});
  return best
 }
 function move(cv,i,key){
  const dirs={ArrowUp:[0,-1],ArrowDown:[0,1],ArrowRight:[1,0],ArrowLeft:[-1,0]};
  const coords=mouse.get(cv),dir=dirs[key];if(!coords||!dir)return -1;
  if(i<0)i=Math.floor(coords.length/2);
  const [x,y]=coords[i];let next=i,score=Infinity;
  coords.forEach(([u,v],j)=>{
   const d=(u-x)*dir[0]+(v-y)*dir[1],o=Math.abs((u-x)*dir[1]-(v-y)*dir[0]);
   if(d>0&&o<d&&d+2*o<score){score=d+2*o;next=j}
  });return next
 }
 return {draw,stats,display,arrow,dot,at,move,legend,color}
})();
