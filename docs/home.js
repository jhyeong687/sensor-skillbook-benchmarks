'use strict';
const handoff=ASSAY.log.filter(r=>r.channels.length), values=from64(ASSAY.thermal,Int16Array), sound=from64(ASSAY.mic,Uint16Array);
const times=handoff.filter(r=>r.t>1&&r.channels.includes('sense_heat')).map(r=>r.t), video=$('assayVideo');
let which='clean',  bowl=0, angles='overhead+right', depthAt=86, depthRange=195, protocol='map', split='id', nDisplay=8, lastFrame=-1, contactLang='';
const seconds=t=>t.toFixed(2)+' s', markVal=n=>(n>0?'+':'')+n.toFixed(4), $text=(k,v)=>{$(k).textContent=v};
const fixTemp=n=>n.toFixed(2)+' °C', isClose=(a,b)=>Math.abs(a-b)<.00001;
const labels={
 look_left:['상단 RGB','Overhead RGB'],look_right:['오른쪽 RGB','Right RGB'],look_wrist:['손목 RGB','Wrist RGB'],
 measure_depth:['깊이','Depth'],sense_heat:['열화상','Thermal'],listen:['마이크','Mic'],feel_contact:['양쪽 촉각','Both pads']
};
const names=channels=>channels.map(k=>T(...labels[k])).join(' + ');
function jump(t){
  render(t,true);
  if(video.readyState>=1)video.currentTime=t;
}
function setAssay(key){
  const t=video.currentTime||0,moving=!video.paused;
  video.pause();which=key;pressed('#moviechoice',key);
  const path='media/assay-'+key+'.mp4';$('movielink').href=path;
  video.poster='media/'+({studio:'studio-0-wide.webp',clean:'clean-0.webp',views:'views-35.webp'}[key]);
  setVideo(video,path,()=>{if(t>0)video.currentTime=t;render(t,true);if(moving)video.play().catch(()=>{})},()=>{$text('cue',T('영상 파일을 찾지 못했습니다. 압축을 모두 풀어 주세요.','Open the full extracted page to load this video.'))});
  videoNote();
}
function videoNote(){
  const v={
    clean:T('MuJoCo에서 기록한 시연용 카메라.','Presentation camera recorded in MuJoCo.'),
    views:T('네 카메라 화면을 한 프레임에 모았다.','Four views arranged on one frame.'),
    studio:T('기록된 위치와 회전으로 Blender에서 재렌더링한 영상.','Blender render driven by logged positions and rotations.')
  };
  $text('videonote',v[which]+' '+T('재생 패널은 전체 분석 기록이다. 제어기에 전달된 관측은 아래 로그와 ‘최근 센서 전달’에 표시된다. 소리를 켜면 합성 클릭을 들을 수 있다.','The replay includes the full instrument record. Only the log and last-delivery field indicate policy inputs. Unmute to hear the synthetic clicks.'));
}
function plot(){
  let out='',x=i=>61+i*92,y=v=>194-(v-20)*20.25;
  for(let t=20;t<=28;t+=2){
    out+='<path d="M47 '+y(t)+'H547" stroke="#d6e0de"/><text x="36" y="'+(y(t)+5)+'" text-anchor="end">'+t+'</text>';
  }
  out+='<text x="14" y="14">°C</text><polyline points="'+ASSAY.temp.map((t,i)=>x(i)+','+y(t)).join(' ')+'" fill="none" stroke="#135cde" stroke-width="3.4" stroke-linejoin="round"/>';
  ASSAY.temp.forEach((v,i)=>{
    out+='<circle cx="'+x(i)+'" cy="'+y(v)+'" r="6" stroke="#fff" stroke-width="2" fill="'+(i===5?'#b35118':'#1154d8')+'"/><g text-anchor="middle"><text font-weight="600" y="'+(y(v)-15)+'" x="'+x(i)+'">'+v.toFixed(2)+'</text><text y="221" x="'+x(i)+'">'+i+'</text></g>';
  });
  out+='<circle id="playhead" r="11.5" fill="none" stroke="#162f38" stroke-width="1.5"/>';
  $('temperature').innerHTML=out;
  $('tempSteps').replaceChildren(...times.map((t,i)=>{
    let b=document.createElement('button');b.textContent=i===0?T('기준','Base'):i+T('회','');
    b.dataset.id=i;b.setAttribute('aria-label',T('온도 측정 ','Reading ')+i+' · '+seconds(t));b.onclick=()=>jump(t);return b;
  }));
  $text('tempCue',T('네 번째 측정까지 21.87 °C에서 27.44 °C로 올랐다. 다섯 번째에는 26.97 °C로 내려갔다. 제어기는 4를 보고했다.','The reading rose from 21.87 °C to 27.44 °C by the fourth press. It fell to 26.97 °C on the fifth. The controller reported four.'));
}
function logView(){
  const phases={start:['초기','Start'],above:['접근','Approach'],check_grip:['파지 확인','Grip check'],wait:['안착','Docking'],press:['누름','Press'],lift_button:['확인','Readout']};
  $('logbook').replaceChildren(...handoff.map(r=>{
    let tr=document.createElement('tr'),a=document.createElement('button');a.className='jump';a.textContent=seconds(r.t);a.onclick=()=>jump(r.t);
    tr.insertCell().append(a);tr.insertCell().textContent=T(...phases[r.phase]);tr.insertCell().textContent=names(r.channels);tr.insertCell().textContent=formatNum(r.payload)+' B';return tr
  }));
  const scenes=[[0,'시작','Start'],[1.75,'접근','Align'],[4.3,'파지','Grasp'],[6.5,'이동','Carry'],[8.95,'놓기','Release'],[13.2,'측정','Read'],[14.4,'누름','Press'],[25.7,'결과','Result']];
  $('sceneChapters').replaceChildren(...scenes.map(([t,k,e])=>{
    let b=document.createElement('button');b.innerHTML='<span>'+T(k,e)+'</span><time>'+t.toFixed(2)+'</time>';b.onclick=()=>jump(t);b.dataset.t=t;return b;
  }));
}
function render(t,refresh=false){
  const i=fit(Math.floor(t*20+1e-5),0,ASSAY.frames-1);
  if(!refresh&&lastFrame===i)return;
  lastFrame=i;t=i/20;
  $text('clock',seconds(t));const cue=ASSAY.cues.find(x=>t>=x[0]&&t<x[1]);
  $text('cue',i===514?T('끝점을 4회로 보고했습니다.','The controller reported an endpoint of four.'):cue?.[en?3:2]||'');
  let n=ASSAY.map[i]*768,ir=values.subarray(n,n+768);
  thermal($('ir'),ir);$text('maxIR',(Math.max(...ir)/10).toFixed(1)+' °C');
  const age=ASSAY.pages[i].map(v=>Math.max(0,Math.round((t-v)*1000)));
  $text('irage',T('부분 프레임 지연 ','Subpage ages ')+age.join(' / ')+' ms');
  ['L','R'].forEach((side,d)=>{$text(side+'force',ASSAY.load[i][d].toFixed(2)+' N');$(side+'m').value=ASSAY.load[i][d]});
  let ctx=$('pcm').getContext('2d');ctx.clearRect(0,0,512,66);ctx.fillStyle='#175ee0';
  for(let j=0;j<50;++j){let val=(sound[i*10-50+j]||0)/32768,w=Math.max(1,64*val);ctx.fillRect(4+j*10.2,33-w/2,7.5,w)}
  const received=handoff.filter(r=>r.t<=t+.00001),last=received.at(-1);
  $text('lastSignal',names(last.channels));$text('stamp',seconds(last.t)+' · '+bytes(last.payload));
  $text('accum','Σ '+bytes(received.reduce((v,r)=>v+r.payload,0)));
  $$('#logbook tr').forEach((r,k)=>r.classList.toggle('hi',isClose(handoff[k].t,last.t)));
  let phase=$$('#sceneChapters button').filter(b=>Number(b.dataset.t)<=t+.00001).at(-1);
  $$('#sceneChapters button').forEach(b=>b.setAttribute('aria-pressed',String(phase===b)));
  let index=times.filter(v=>v<=t+.0001).length-1;pressed('#tempSteps',String(index));
  const ring=$('playhead');ring.setAttribute('visibility',index<0?'hidden':'visible');if(index>=0){ring.setAttribute('cx',61+index*92);ring.setAttribute('cy',194-(ASSAY.temp[index]-20)*20.25)}
}
function replay(){
  if(video.paused||video.ended)return;
  render(video.currentTime);requestAnimationFrame(replay)
}
function setContact(){
  const lang=T('ko','en');if(contactLang===lang)return;
  contactLang=lang;const v=$('contactMovie'),t=v.currentTime||0,path='media/contact-plate.'+lang+'.mp4';
  $('contactDownload').href=path;v.poster='media/contact-cover.'+lang+'.webp';
  setVideo(v,path,()=>{if(t>0)v.currentTime=t});
}
function chooseBowl(id,movie=true){
  bowl=+id;pressed('#bowlselect',bowl);
  const slots=T(['앞','가운데','뒤'],['Front','Middle','Back']),letters=['①','②','③'];
  const a=BOWL.roi[bowl],s=a.indexOf(Math.max(...a));$text('best',T('가장 따뜻한 위치','Warmest')+' '+letters[s]+'  '+fixTemp(a[s]));
  $('rgbPins').innerHTML=BOWL.rgb_centers.map(([u,v],j)=>'<b style="left:'+u/3.84+'%;top:'+v/2.88+'%">'+(j+1)+'</b>').join('');
  thermal($('thermalBowl'),BOWL.hot[bowl],BOWL.pixel);
  $('temperatures').innerHTML=a.map((q,j)=>'<div class="'+(j===s?'warm':'')+'">'+letters[j]+' '+slots[j]+' <b>'+fixTemp(q)+'</b></div>').join('');
  if(movie){const key=['front','middle','back'][bowl];$('bowlMovie').poster='views/bowl-'+key+'-0.webp';setVideo($('bowlMovie'),'media/bowl-'+key+'.mp4')}
}
const views={overhead:['상단','Overhead'],right:['오른쪽 어깨','Right shoulder'],left:['왼쪽 어깨','Left shoulder'],inner_l:['안쪽 왼편','Inner left'],inner_r:['안쪽 오른편','Inner right'],native:['기본 시점','Default view'],front:['전방','Front']};
function cameras(key){
  angles=key;pressed('#angles',key);
  const t=$('viewtime').value,pair=key.split('+'),m=RESULTS.mount.verification.rgb[key];
  [...pair,'wrist'].forEach((v,i)=>{$('im'+'ABC'[i]).src='views/'+v+'_'+t+'.webp';if(i<2)$text('cap'+'AB'[i],'AB'[i]+' · '+T(...views[v]))});
  const metrics=[[T('평균 가림','Mean occlusion'),(100*m.mean_covered).toFixed(2)+'%'],[T('최소 가시 면적','Min. visible area'),formatNum(m.min_px)+' px'],[T('두 시점 중 큰 투영 오차','Larger projection error'),Math.max(...pair.map(k=>RESULTS.optical.verification[k].max_plane5_mm)).toFixed(2)+' mm']];
  $('pairMetrics').innerHTML=metrics.map(([l,v])=>'<div><span>'+l+'</span><b>'+v+'</b></div>').join('');
}
const buffers={},scale=[[26,51,77],[26,113,153],[27,170,155],[162,210,138],[250,225,124]];
function depth(){
  pressed('#depthAt',depthAt);pressed('#depthRange',depthRange);$('depthRGB').src='views/depth_wrist_'+depthAt+'.webp';
  const vals=buffers[depthAt]??(buffers[depthAt]=from64(DEPTH[depthAt],Float32Array));
  const low=Math.fround(depthRange*.001),high=Math.fround(depthRange===195?2:.5);
  const ctx=$('depthDraw').getContext('2d'),z=ctx.createImageData(384,288);let accepted=0;
  vals.forEach((v,i)=>{
    if(v>=low&&v<=high){
      const q=fit((Math.round(v*1000)-40)/360,0,1)*4,left=Math.floor(q),u=q-left,right=Math.min(4,left+1);
      for(let j=0;j<3;j++)z.data[4*i+j]=scale[left][j]*(1-u)+scale[right][j]*u;
      accepted++;
    }
    z.data[4*i+3]=255
  });
  ctx.putImageData(z,0,0);
  $('depthStat').innerHTML='<b>'+formatNum(accepted)+'</b> / '+formatNum(vals.length)+' px &nbsp;·&nbsp; '+(accepted/vals.length*100).toFixed(1)+'%';
  $text('depthSent',depthAt===35&&depthRange===195?T('이 시점과 거리 설정에서 제어기가 깊이를 요청했다.','The controller requested depth at this time and range.'):T('저장한 깊이 버퍼를 다시 계산한 진단 화면이다.','Diagnostic reconstruction from a recorded depth buffer.'));
}
function gallery(){
  const q=$('taskFilter').value.trim().toLowerCase().replace(/[\s_]+/g,' '),set=$('suite').value;
  const rows=(set==='all'?Object.values(STOCK).flat():STOCK[set]).filter(a=>(a[0]+' '+(KO_TASKS[a[0]]?.ko||'')).toLowerCase().replace(/_/g,' ').includes(q));
  $text('found',Math.min(nDisplay,rows.length)+' / '+rows.length+' '+T('장면','Scenes'));
  $('more').hidden=nDisplay>=rows.length;
  $('gallery').replaceChildren(...rows.slice(0,nDisplay).map(([task,key,h])=>{
    const f=document.createElement('figure'),img=document.createElement('img'),c=document.createElement('figcaption'),tiny=document.createElement('small');
    img.src='views/tasks/'+key+'.webp';img.loading='lazy';img.width=128;img.height=128;img.alt=KO_TASKS[task]?.ko||task.replace(/_/g,' ');c.textContent=img.alt;tiny.textContent=h;f.append(img,c,tiny);return f;
  }));
  if(!rows.length){
    let p=document.createElement('p');p.textContent=T('검색어와 일치하는 과제가 없습니다.','No tasks match the current filter.');$('gallery').append(p)
  }
}
bind('#moviechoice',setAssay);bind('#bowlselect',chooseBowl);bind('#angles',cameras);
bind('#depthAt',v=>{depthAt=Number(v);depth()});bind('#depthRange',v=>{depthRange=Number(v);depth()});


$('viewtime').replaceChildren(...[0,35,86,126,177,264,288].map(i=>new Option(seconds(i/20),String(i))));
$('viewtime').value=86;$('viewtime').onchange=()=>cameras(angles);
$('suite').replaceChildren(new Option('LIBERO · 130','all'),...Object.entries(STOCK).map(([k,a])=>new Option(k.replace('_',' ').toUpperCase()+' · '+a.length,k)));
$('suite').onchange=$('taskFilter').oninput=()=>{nDisplay=8;gallery()};$('more').onclick=()=>{nDisplay+=12;gallery()};
video.addEventListener('play',replay);['timeupdate','seeked','seeking','loadeddata','ended'].forEach(h=>video.addEventListener(h,()=>render(video.currentTime)));
let first=true;
initialize(()=>{
  logView();plot();videoNote();if(first)setAssay('clean');setContact();
  render(video.currentTime||0,true);chooseBowl(bowl,first);
  $('layoutLink').href=$('layout').src='figures/sensor-layout.'+T('ko','en')+'.png';
  cameras(angles);depth();gallery();first=false;
});

(()=>{
 const select=$('infoTask');
 const tasks=Object.values(KO_TASKS).sort((x,y)=>x.idx-y.idx);
 for(const [label,opts] of [['대표 과제',tasks.filter(x=>x.code)],['추가 환경',[{code:'Heat',ko:'가장 따뜻한 그릇 선택'},{code:'lab',ko:'시료 측정과 버튼 누르기'},{code:'M3L',ko:'핀 삽입'}]],['그 외 LIBERO',tasks.filter(x=>!x.code)]]){
  const group=document.createElement('optgroup');group.label=label;
  for(const r of opts)group.append(new Option((r.code||r.idx)+' · '+r.ko,r.code||String(r.idx)));
  select.append(group)
 }
 select.value='O1';
 select.onchange=()=>{
  const k=select.value;
  $('infoCommand').textContent='bash benchmark.sh info '+k;
  $('infoDetails').textContent=k==='M3L'?'핀 삽입 · 동작 3축 · 22ms · 깊이 70~500mm':(k==='lab'||k==='Heat'?'추가 환경 · 동작 7축 · 50ms · 깊이 195~2,000mm':'LIBERO · 동작 7축 · 50ms · 깊이 70~2,000mm');
 };
 select.onchange()
})();
