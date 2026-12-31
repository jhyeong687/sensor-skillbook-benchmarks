'use strict';
// All geometric depths are in metres. Unit conversions occur only at presentation time.
const formScale=[[17,42,53],[23,81,102],[14,128,141],[33,180,166],[122,221,168],[243,230,121],[255,165,76],[245,105,66]];
const isField=(name)=>name==='depth'||name==='load';
function formColor(v,kind){
  const amount=kind==='depth'?Math.pow(Math.max(0,v)/250,.49):Math.sqrt(Math.max(0,v)/32);
  return gradient(formScale,amount)
}
function fieldMetrics(m,force){
  let mass=0,peak=0,count=0,best=-1,x=0,y=0;
  for(let j=0;j<m.length;j++){
    const z=m[j];mass+=z;
    if(z>0){count++;x+=(j%32+.5)*z;y+=(Math.floor(j/32)+.5)*z}
    if(z>peak){best=j;peak=z}
  }
  return {mass,peak,count,best,area:count/4,x:mass?x/mass:0,y:mass?y/mass:0,gain:mass?force/mass:0}
}
function drawField(canvas,m,q,kind,selected=-1){
  const g=canvas.getContext('2d'),w=canvas.width,c=w/32,gap=Math.max(.7,c*.05),u=w/512;
  g.save();g.fillStyle='#264853';g.fillRect(0,0,w,w);
  for(let j=0;j<1024;j++){
    const x=j%32*c,y=(31-Math.floor(j/32))*c;
    const v=kind==='depth'?m[j]*1e6:m[j]*q.gain*1e3;
    g.fillStyle=formColor(v,kind);g.fillRect(x+gap*.5,y+gap*.5,c-gap,c-gap);
  }
  g.beginPath();g.setLineDash([5*u,6*u]);g.strokeStyle='#cce8e345';g.lineWidth=1.35*u;
  g.moveTo(w/2,0);g.lineTo(w/2,w);g.moveTo(0,w/2);g.lineTo(w,w/2);g.stroke();g.setLineDash([]);
  // Draw the measured support boundary without extending or interpolating the cells.
  if(q.count&&q.count<1024){
    g.beginPath();g.strokeStyle='#e1ffecaa';g.lineWidth=1.35*u;
    for(let j=0;j<1024;j++)if(m[j]>0){
      let x=j%32*c,y=(31-Math.floor(j/32))*c;
      if(j%32===0||!m[j-1]){g.moveTo(x,y);g.lineTo(x,y+c)}
      if(j%32===31||!m[j+1]){g.moveTo(x+c,y);g.lineTo(x+c,y+c)}
      if(!m[j+32]){g.moveTo(x,y);g.lineTo(x+c,y)}
      if(!m[j-32]){g.moveTo(x,y+c);g.lineTo(x+c,y+c)}
    }
    g.stroke()
  }
  if(selected>=0){
    const x=selected%32*c,y=(31-Math.floor(selected/32))*c;
    g.strokeStyle='#0b2a3e';g.lineWidth=6*u;g.strokeRect(x,y,c,c);
    g.strokeStyle='#fff';g.lineWidth=2.5*u;g.strokeRect(x,y,c,c)
  }
  g.restore()
}
function fieldStrip(canvas,kind){
  const g=canvas.getContext('2d'),w=canvas.width;
  for(let j=0;j<w;j++){
    const x=j/(w-1);
    g.fillStyle=formColor(x*(kind==='depth'?250:32),kind);g.fillRect(j,0,1,canvas.height)
  }
}
function depthAtlas(src){
  const rows=from64(src.rows,Float32Array),ref=from64(src.index,Uint16Array);
  if(ref.length!==src.n*64)throw Error('Unexpected surface atlas length');
  return function(i,s){
    const o=new Float32Array(1024);
    for(let k=0;k<32;k++){let p=ref[64*i+32*s+k]*32;o.set(rows.subarray(p,p+32),32*k)}
    return o
  }
}
