'use strict';
/* Left then right. Row is +V upward on the display. The stored map is unfiltered. */
function sumPad(frame,w,side=0) {
  const a=side*w*w*3;
  let u=0,v=0,n=0,s=0,x=0,y=0,p=0,count=0,cell=-1;
  for(let i=0;i<w*w;i++){
    let j=a+i*3,q=frame[j],r=frame[j+1],f=frame[j+2],m=Math.max(f,0),norm=q*q+r*r+f*f;
    u+=q;v+=r;n+=f;s+=m;x+=m*((i%w+.5)*2/w-1);y+=m*((Math.floor(i/w)+.5)*2/w-1);
    if(norm>0) count++;
    if(norm>p){p=norm;cell=i}
  }
  return {u,v,n,x:s>=.01?x/s:0,y:s>=.01?y/s:0,valid:Number(s>=.01),count,cell};
}
const padScale=[[19,44,55],[19,95,119],[22,171,165],[132,230,173],[255,235,124],[255,151,74]],
      dropScale=[[19,44,55],[41,76,142],[94,156,248],[165,200,255]],
      shearScale=[[19,44,55],[40,96,176],[110,154,247],[205,200,255],[255,237,193]];
function padTint(q,full,kind){
  return gradient(kind==='shear'?shearScale:q<0?dropScale:padScale,Math.sqrt(Math.min(1,Math.abs(q)/full)))
}
function drawPad(canvas,frame,w,side,stats,{mode='n',baseline=null,maxN=8,maxS=13,selected=-1,drawCentroid=true,arrows:drawArrows=true}={}){
  const g=canvas.getContext('2d'),size=canvas.width,cell=size/w,offset=side*w*w*3,unit=size/512;
  g.save();g.fillStyle='#25444f';g.fillRect(0,0,size,size);
  const gap=Math.max(.65*unit,cell*.052);
  let arrows=[];
  for(let i=0;i<w*w;i++){
    const x=i%w*cell,y=(w-1-Math.floor(i/w))*cell,j=offset+i*3;
    const u=frame[j]-(baseline?baseline[j]:0),v=frame[j+1]-(baseline?baseline[j+1]:0),n=frame[j+2]-(baseline?baseline[j+2]:0);
    let mag=Math.hypot(u,v);
    const a=mode==='shear'?mag:n;
    g.fillStyle=padTint(a,mode==='shear'?maxS:maxN,mode);
    g.fillRect(x+gap/2,y+gap/2,cell-gap,cell-gap);
    if(drawArrows&&mag>0.0001)arrows.push([mag,x+cell*.5,y+cell*.5,u/mag,-v/mag]);
  }
  g.strokeStyle='#afdcda44';g.setLineDash([unit*5,unit*5]);g.lineWidth=unit*1.3;
  g.beginPath();g.moveTo(size/2,0);g.lineTo(size/2,size);g.moveTo(0,size/2);g.lineTo(size,size/2);g.stroke();
  g.setLineDash([]);
  if(drawCentroid&&stats.valid){
    const x=(stats.x+1)/2*size,y=(1-stats.y)/2*size,r=unit*13;
    g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.strokeStyle='#062026ec';g.lineWidth=unit*6;g.stroke();
    g.strokeStyle='#fff';g.lineWidth=unit*3;g.stroke();
  }
  g.lineJoin=g.lineCap='round';
  for(let [m,x,y,dx,dy] of arrows.sort((a,b)=>b[0]-a[0]).slice(0,mode==='shear'?12:4)){
    const length=(w>=32?31:50)*unit*(.5+Math.sqrt(Math.min(m/maxS,1.0))),f=unit*7;
    g.beginPath();g.moveTo(x,y);x+=dx*length;y+=dy*length;
    g.lineTo(x,y);g.lineTo(x-dx*f*1.5+dy*f,y-dy*f*1.5-dx*f);g.moveTo(x,y);g.lineTo(x-dx*f*1.5-dy*f,y-dy*f*1.5+dx*f);
    g.lineWidth=unit*6.5;g.strokeStyle='#051921';g.stroke();g.lineWidth=unit*3;g.strokeStyle='#ffffff';g.stroke()
  }
  if(selected>=0){
    let x=selected%w*cell,y=(w-1-Math.floor(selected/w))*cell;
    g.strokeStyle='#ffffff';g.lineWidth=2.8*unit;g.strokeRect(x+unit,y+unit,cell-2*unit,cell-2*unit);
    g.setLineDash([unit*5,unit*5]);g.strokeStyle='#ffedd397';g.lineWidth=1.3*unit;
    g.beginPath();g.moveTo(x+cell/2,0);g.lineTo(x+cell/2,size);g.moveTo(0,y+cell/2);g.lineTo(size,y+cell/2);g.stroke();
  }
  g.restore();
}
function padPointer(c,w,e){
  const b=c.getBoundingClientRect();
  return fit(Math.floor((b.bottom-e.clientY)*w/b.height),0,w-1)*w+fit(Math.floor((e.clientX-b.left)*w/b.width),0,w-1)
}
function timeRule(rule,loads,k=3){
  const n=loads.length; k=Math.min(k,n);
  if(rule==='latest')return [n-1];
  if(rule==='all')return loads.map((_,i)=>i);
  if(rule==='uniform')return Array.from({length:k},(_,i)=>Math.floor((i+.5)*(n/k)));
  if(rule==='peak'){
    let first=0,res=[];
    for(let i=0;i<k;i++){
      let last=first+Math.floor(n/k)+(i<n%k),z=first;
      for(let j=first+1;j<last;j++)if(Math.max(...loads[j])>Math.max(...loads[z]))z=j;
      res.push(z);first=last
    }
    return res;
  }
  let chosen=[],active=false;
  for(let i=0;i<n&&chosen.length<k;i++){
    let z=Math.min(...loads[i]);
    if((!active&&z>=.2)||(active&&z<=.1)){active=!active;chosen.push(i)}
  }
  for(let j=n-1;chosen.length<k&&j>=0;j--)if(!chosen.includes(j))chosen.push(j);
  return chosen.sort((a,b)=>a-b);
}
function tactileStrip(canvas,maxV,mode,signed){
  const g=canvas.getContext('2d'),w=canvas.width,h=canvas.height;
  for(let i=0;i<w;i++){
    const value=(signed?2*i/(w-1)-1:i/(w-1))*maxV;
    g.fillStyle=padTint(value,maxV,mode);g.fillRect(i,0,1,h)
  }
}
function forceText(n,digits=3){return (Math.abs(n)<.5*Math.pow(10,-digits)?0:n).toFixed(digits).replace('-', '−')}
