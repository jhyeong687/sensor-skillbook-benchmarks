'use strict';
const $=s=>document.getElementById(s), $$=s=>Array.from(document.querySelectorAll(s)), fit=(x,a,b)=>Math.max(a,Math.min(b,x));
let en=false, T=(a,b)=>en?b:a;
function wording(){
  document.documentElement.lang=T('ko','en');
  $$('[data-ko]').forEach(x=>x.textContent=en?x.dataset.en:x.dataset.ko);
  $$('[data-ako]').forEach(x=>x.setAttribute('aria-label',en?x.dataset.aen:x.dataset.ako));
  $$('a[data-local]').forEach(a=>{let t=a.dataset.local.split('#');a.href=t[0]+(en?(t[0].includes('?')?'&':'?')+'lang=en':'')+(t[1]?'#'+t[1]:'')});
  if($('lang'))$('lang').textContent=T('EN','한국어');
}
function initialize(fn){
  wording();fn();
  if($('lang'))$('lang').onclick=()=>{en=!en;wording();fn()};
}
function pressed(parent,key){$$(parent+' button[data-id]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.id===String(key))))}
function bind(parent,fn){$$(parent+' button[data-id]').forEach(b=>b.onclick=()=>{fn(b.dataset.id);pressed(parent,b.dataset.id)})}
function formatNum(n){return Number(n).toLocaleString('en-US')}
function bytes(n){return n<1024?n+' B':n<1048576?(n/1024).toFixed(n%1024===0?0:2)+' KiB':(n/1048576).toFixed(2)+' MiB'}
function from64(data,clazz){
  const bin=atob(data),out=new Uint8Array(bin.length);
  for(let i=0;i<out.length;i++)out[i]=bin.charCodeAt(i);
  return new clazz(out.buffer)
}
function exportFile(name,data,mime='text/csv;charset=utf-8'){
  const url=URL.createObjectURL(new Blob([data],{type:mime})),a=document.createElement('a');
  a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
function gradient(colors,t){
  const p=fit(t,0,1)*(colors.length-1),a=Math.floor(p),u=p-a,b=Math.min(colors.length-1,a+1);
  return 'rgb('+colors[a].map((x,j)=>Math.round(x*(1-u)+colors[b][j]*u)).join(',')+')'
}
function heatColor(v){
  let stops=[9,14,18,21,22,24.5,27,30,35,40],colors=[[22,51,95],[26,85,161],[50,89,165],[66,61,135],[82,53,124],[149,58,128],[213,82,89],[244,137,65],[255,211,97],[255,250,204]];
  let i=1;while(i<stops.length-1&&v>stops[i])i++;
  return gradient([colors[i-1],colors[i]],(v-stops[i-1])/(stops[i]-stops[i-1]))
}
function thermal(canvas,arr,boxes=[]){
  const ctx=canvas.getContext('2d'),z=canvas.width/32;
  arr.forEach((v,i)=>{ctx.fillStyle=heatColor(v/10);ctx.fillRect(i%32*z,Math.floor(i/32)*z,z,z)});
  for(let j=0;j<boxes.length;j++){
    const [x,y]=boxes[j];ctx.beginPath();ctx.arc(x*z,y*z,1.65*z,0,Math.PI*2);
    ctx.strokeStyle='#112222aa';ctx.lineWidth=.19*z;ctx.stroke();ctx.strokeStyle='#fff';ctx.lineWidth=.1*z;ctx.stroke();
    ctx.font='600 '+z*1.85+'px -apple-system, sans-serif';ctx.lineWidth=.34*z;ctx.strokeStyle='#122937';ctx.strokeText(String(j+1),(x+2.1)*z,(y+.6)*z);
    ctx.fillStyle='#fff';ctx.fillText(String(j+1),(x+2.1)*z,(y+.6)*z)
  }
}

// Some static hosts serve a complete MP4 without byte-range support. Chromium
// then exposes a zero-length seekable range. Bind a same-origin blob only there.
let localMedia=new WeakMap();
function setVideo(video,path,onReady,onError){
  let previous=localMedia.get(video);
  if(previous){
    previous.abort.abort();
    video.onloadedmetadata=video.onerror=null;
    video.pause();video.removeAttribute('src');video.load();
    // WebKit can finish a byte-range request asynchronously after load().
    if(previous.url)setTimeout(()=>URL.revokeObjectURL(previous.url),4000)
  }
  const c={abort:new AbortController(),url:null,local:false,ready:false};
  localMedia.set(video,c);
  const belongs=()=>localMedia.get(video)===c;
  async function blob(){
    c.local=true;
    try {
      const res=await fetch(path,{signal:c.abort.signal,mode:'same-origin'});
      if(!res.ok)throw Error('Media '+res.status);
      const file=await res.blob();
      if(!belongs())return;
      c.url=URL.createObjectURL(new Blob([file],{type:'video/mp4'}));
      video.src=c.url;video.load();
    }catch(e){if(belongs())onError?.(e)}
  }
  // A previous clip can finish loading while the next blob is being fetched.
  const matches=()=>belongs()&&video.readyState>=1&&video.currentSrc===(c.local?c.url:new URL(path,document.baseURI).href);
  video.onerror=()=>{if(belongs()&&(!c.local||c.url&&video.currentSrc===c.url)&&video.error)onError?.(video.error)};
  video.onloadedmetadata=()=>{
    if(!matches()||c.ready)return;
    if(!c.local&&/^https?:$/.test(location.protocol)&&(!video.seekable.length||video.seekable.end(video.seekable.length-1)<video.duration-.05)){blob();return}
    c.ready=true;onReady?.()
  };
  if(/^https?:$/.test(location.protocol)&&['127.0.0.1','localhost','[::1]'].includes(location.hostname)){blob();return}
  video.src=path;video.load()
}
