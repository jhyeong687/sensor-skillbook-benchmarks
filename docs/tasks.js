'use strict';
(()=>{
const video=$('scene'), params=new URLSearchParams(location.search),fieldText=(key,str)=>{$(key).textContent=str},fc=formatNum;
const groups=[['공간','S1','S2'],['물체','O1','O2'],['목표','G1','G2','G3','G4'],['90','K1','K2'],['10','L1','L2'],['온도','T1','T2','T3']];
const chips={look_left:['외부 A','View A'],look_right:['외부 B','View B'],look_wrist:['손목','Wrist'],feel_contact:['촉각','Touch'],sense_heat:['열화상','Heat'],listen:['소리','Audio'],measure_depth:['깊이','Depth']};
const item=c=>PANEL.tasks.find(r=>r.code===c), name=t=>T(t.label_ko,t.label_en),fixed=x=>Math.round(x*100)/100,
 count=x=>x==null?'—':fc(fixed(x)),pct=x=>x==null?'—':(x*100).toFixed(1)+'%',track=(n,f)=>Array.from({length:n},(_,i)=>f(i)).join('');
let task=item((params.get('case')||'O1').toUpperCase())||item('O1'),requested=Number(params.get('demo')||'0'),
ep=task.episodes.find(a=>a.demo===requested)||task.episodes[0],mode='skill',data=null,pos=0,generation=0,active=false,raf=0;
let ready=false,wasPlaying=false,targetTag='',script=null,caseCode=task.code;
let manualPoint=null;
SkillForce.legend($('taskScale'));
function catalog(){
 const word=$('search').value.toLowerCase().trim(),filter=$('suiteFilter').value,
 list=PANEL.catalog.filter(q=>(filter==='all'||filter===q.suite)&&[q.code,q.task,KO_TASKS[q.task]?.ko,q.task.replaceAll('_',' '),q.suite,q.code?name(item(q.code)):''].join(' ').toLowerCase().includes(word));
 fieldText('rowCount',list.length+' / 130');
 $('catalog').innerHTML='<thead><tr><th>'+T('묶음','Suite')+'</th><th>'+T('원본 과제','Original task')+'</th><th>'+T('시연','Demos')+'</th><th>'+T('상태 일치','Matched')+'</th><th>'+T('손','Hand')+'</th><th>'+T('패드','Pad')+'</th><th>'+T('눌림','Print')+'</th><th>'+T('목표','Final')+'</th></tr></thead><tbody>'+list.map(r=>'<tr><td>'+r.suite.slice(7).toUpperCase()+'</td><td>'+(r.code?'<button data-code="'+r.code+'">'+r.code+' ↗</button> ':'')+'<a href="'+PANEL.repo+r.dataset+'" target="_blank" rel="noopener">'+(KO_TASKS[r.task]?.ko||r.task.replaceAll('_',' '))+(r.alias?' †':'')+'</a></td>'+[r.episodes,r.exact_state,r.hand_demos,r.pad_demos,r.field_demos,r.terminal].map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody>';
 $$('#catalog button').forEach(b=>b.onclick=()=>select(b.dataset.code,0,true));
}
function table(){
 const vals=['ID',T('과제','Task'),T('핵심 관측','Focus'),T('손','Hand'),T('패드','Pad'),T('눌림','Imprint'),T('양쪽','Both'),T('원래 목표','Final')];
 $('pickTable').innerHTML='<thead><tr>'+vals.map(k=>'<th>'+k+'</th>').join('')+'</tr></thead><tbody>'+PANEL.tasks.map(t=>{
 const v=t.results;return '<tr data-code="'+t.code+'" class="'+(t.code===task.code?'current ':'')+(t.code.endsWith('1')?'startSet':'')+'"><td>'+t.code+'</td><td><button data-task="'+t.code+'">'+name(t)+' ↗</button></td><td>'+t.focus.map(f=>T(...chips[f])).join(' · ')+'</td>'+[v.hand_demos,v.pad_demos,v.field_demos,v.bimanual_demos,v.terminal].map(x=>'<td><span class="rateNumber" style="--rate:'+x*10+'%">'+x+'</span></td>').join('')+'</tr>'
 }).join('')+'</tbody>';
 $$('#pickTable tbody tr').forEach(tr=>tr.onclick=()=>select(tr.dataset.code,0,true));
}
function selection(){
 const r=task.results,p=task.view,v=task.gates,who=name(task);
 $('choices').innerHTML=groups.map(([suite,...codes])=>'<div><span>'+suite+'</span><div>'+codes.map(id=>'<button title="'+name(item(id))+'" aria-label="'+id+' '+name(item(id))+'" data-c="'+id+'" aria-pressed="'+(task.code===id)+'">'+id+'</button>').join('')+'</div></div>').join('');
 $$('#choices button').forEach(b=>b.onclick=()=>select(b.dataset.c));
 const opts=PANEL.tasks.map(t=>new Option(t.code+'  '+name(t),t.code));
 $('quick').replaceChildren(...opts);$('quick').value=task.code;
 $('demo').replaceChildren(...task.episodes.map(x=>new Option('demo_'+x.demo+(x.terminal?' ✓':' ↯'),x.demo)));$('demo').value=String(ep.demo);
 fieldText('suiteTitle',task.code+'    /    '+task.suite.toUpperCase().replace('_',' · ')+(task.group==='main'?T('    /    본 과제','    /    CORE'):T('    /    온도 대조군','    /    POSITION CONTROL')));
 fieldText('taskTitle',who);['why','test','reject'].forEach((k,i)=>fieldText(k,T(...task.logic[i])));
 $('sensors').innerHTML=task.focus.map(k=>'<span title="'+k+'">'+T(...chips[k])+'</span>').join('')+(task.group==='main'?'':'<a data-local="index.html?scene=Heat&amp;contact=1#streams" href="index.html?scene=Heat&amp;contact=1'+(en?'&amp;lang=en':'')+'#streams">+ '+T('열 개입','Thermal intervention')+' ↗</a>');
 fieldText('measured',T(task.code+'에서 얻은 신호','Signals in '+task.code));
 $('srcTask').href=PANEL.suite_src+task.suite+'/'+task.task+'.bddl';$('srcDemo').href=PANEL.repo+r.dataset;
 fieldText('bddl',task.task);
 fieldText('exploreContact',T('10개 시연 중 손 전체의 외부 접촉은 '+r.hand_demos+'개, 패드 접촉은 '+r.pad_demos+'개, 눌림은 '+r.field_demos+'개에서 관찰됐다. 양쪽이 동시에 닿은 시간의 중앙값은 '+fixed(r.median_bilateral_s)+'초다.',r.hand_demos+' of 10 had external hand contact, '+r.pad_demos+' had pad loads and '+r.field_demos+' had an imprint. Median bilateral contact was '+fixed(r.median_bilateral_s)+' s.'));
 fieldText('cameraIntro',T('시작할 때 첫 목표가 전혀 보이지 않은 시연은 A에서 '+p.initial_A_zero+'개, B에서 '+p.initial_B_zero+'개, 손목에서 '+p.initial_W_zero+'개였다. 표에는 첫 접촉 전후의 픽셀 수를 표시했다.',p.initial_A_zero+' initially lacked target pixels in A, '+p.initial_B_zero+' in B, and '+p.initial_W_zero+' at the wrist. Counts below use the first target.'));
 const labels={bilateral:T('양쪽 패드 필수','Both pads'),pad_force:T('패드 한쪽 이상','Either pad'),angular:T('각도 격자','Angular grid'),wrench:T('손 전체','Whole hand')};
 $('what').innerHTML='<div class="barcaption"><span>'+T('검출 규칙','Detector')+'</span><span>'+T('재현율','Recall')+'</span><span>'+T('정밀도','Precision')+'</span></div>'+Object.entries(labels).map(([src,label])=>'<div class="compareRow"><span>'+label+'</span><i><span style="width:'+100*v[src].recall+'%"></span></i><b>'+pct(v[src].recall)+'</b><b>'+pct(v[src].precision)+'</b></div>').join('');
 $('cameraStats').innerHTML='<table><thead><tr><th>'+T('목표 픽셀','Pixels')+'</th><th>'+T('시작','Start')+'</th><th>−0.5 s</th><th>'+T('첫 접촉','Contact')+'</th></tr></thead><tbody>'+['A','B','W','D195','D70'].map((f,i)=>'<tr><td>'+[T('외부 A','View A'),T('외부 B','View B'),T('손목 RGB','Wrist RGB'),'D · 195 mm','D · 70 mm'][i]+'</td>'+['start','approach','contact'].map(s=>'<td>'+count(p['med_'+s+'_'+f])+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
 $('episodes').innerHTML=task.episodes.map(x=>'<button aria-pressed="'+(x.demo===ep.demo)+'" data-demo="'+x.demo+'"><span>#'+('0'+x.demo).slice(-2)+'</span><i class="handBar" style="width:'+100*x.hand_external_times/x.nt+'%"></i><i class="padBar" style="width:'+100*x.external_times/x.nt+'%"></i><b>'+T(x.terminal?'충족':'미충족',x.terminal?'Met':'Missed')+'</b></button>').join('')+'<p class="fine">'+T('파란 막대는 손 전체, 주황 막대는 패드의 외부 접촉 시간 비율이다. 각 시연을 누르면 영상이 바뀐다.','Blue and orange indicate the share of time with external hand and pad contact. Select a demo to load it.')+'</p>';
 $$('#episodes button').forEach(b=>b.onclick=()=>{select(task.code,Number(b.dataset.demo));$('replay').scrollIntoView({block:'start'})});
 fieldText('outcome',T(ep.terminal?'원래 목표 충족':ep.ever?'도중 충족 · 종료 시 미충족':'원래 목표 미충족',ep.terminal?'Terminal goal met':ep.ever?'Reached, then lost':'Terminal goal missed'));
 $('outcome').className=ep.terminal?'':'missed';
 $('clip').href='media/stock/'+ep.tag+'.mp4';$('clip').download='LIBERO-'+ep.tag+'.mp4';
 const key=ep.criterion==='area'?T('외부 접촉 중 온전히 표현한 칸이 가장 많은 순간','the largest fully supported external imprint'):ep.criterion==='target'?T('목표에 닿은 시점들의 가운데 순간','the middle active target-contact sample'):T('손 외부 접촉 구간의 가운데 순간','the middle hand-contact sample');
 fieldText('keyRule',T('대표 장면은 '+key+'이다. 재생 중인 동작은 공개 시연의 재실행이다.','The key frame is '+key+'. This is a local replay of public actions.'));
 pressed('#fieldMode',mode);syncButtons();table();
}
function cameras(){
 const old=$('cameraCase').value||caseCode;
 $('cameraCase').replaceChildren(...PANEL.tasks.map(t=>new Option(t.code+'  '+name(t),t.code)));
 $('cameraCase').value=old;
 const data=MOUNTS[old],q=data.pictures;
 fieldText('mountTime','demo_2    /    '+(data.step[1]/20).toFixed(2)+' s');
 const labels={look_left:T('외부 A · 원본','Original A'),look_wrist:T('손목 · 원본','Original wrist'),front:T('추가 B · 기존','Original B'),high_left:T('추가 B · 높은 왼쪽','B · High left'),mm_195:T('깊이 · 195 mm','Depth · 195 mm'),mm_70:T('깊이 · 70 mm','Depth · 70 mm')};
 $('mountGrid').innerHTML=Object.keys(labels).map(k=>'<figure><canvas id="pic_'+k+'" width="128" height="128" role="img" aria-label="'+labels[k]+'"></canvas><figcaption>'+labels[k]+'</figcaption>'+(k.startsWith('mm')?'<b>'+fc(data.step[k==='mm_195'?3:4])+' px</b>':'')+'</figure>').join('');
 for(const k of Object.keys(labels)){
  const ctx=$('pic_'+k).getContext('2d'),pic=ctx.createImageData(128,128);
  if(k.startsWith('mm')){
   const a=from64(q[k],Uint16Array);
   for(let j=0;j<a.length;j++){
     const x=fit((a[j]-70)/400,0,1);
     pic.data.set(a[j]?[Math.round(245-208*x),Math.round(228-137*x),Math.round(113+69*x),255]:[12,21,42,255],4*j)
   }
  }else{
   const a=from64(q[k],Uint8Array);
   for(let j=0;j<128*128;j++)pic.data.set([a[j*3],a[j*3+1],a[j*3+2],255],j*4)
  }
  ctx.putImageData(pic,0,0)
 }
 $('candidateTable').innerHTML='<thead><tr><th>'+T('후보','Pose')+'</th><th>XYZ (m)</th><th>vfov</th><th>'+T('팔 간격','Arm gap')+'</th><th>'+T('최저','Worst')+'</th><th>'+T('평균','Mean')+'</th></tr></thead><tbody>'+PANEL.mount.development.candidates.map(q=>{
  const [xyz,_,vf]=PANEL.candidates[q.view];return '<tr class="'+(PANEL.mount.choice===q.view?'current':'')+'"><td>'+q.view+'</td><td>'+xyz.join(', ')+'</td><td>'+vf+'°</td><td>'+q.min_arm_mm.toFixed(1)+' mm</td><td>'+q.worst_task.toFixed(3)+'</td><td>'+q.mean_support.toFixed(3)+'</td></tr>'
 }).join('')+'</tbody>';
}
function syncButtons(){
 fieldText('play',!video.paused?T('Ⅱ  정지','Ⅱ  Pause'):T('▶  재생','▶  Play'));
 fieldText('sound',video.muted?T('소리 켜기','Unmute'):T('소리 끄기','Mute'));
 $('sound').setAttribute('aria-pressed',String(!video.muted));
}
function buttons(set){
 $$('.playerActions button,.playerActions select,#seek,#traceHit,#trialCSV,#movieButton').forEach(b=>b.disabled=!set);
}
function cycle(){
 if(video.paused||!ready)return;
 show(Math.floor(video.currentTime*100+.00001));raf=requestAnimationFrame(cycle)
}
function play(){
 if(!ready)return;
 if(!video.paused){video.pause();return}
 if(pos>=data.nt-1)jump(0);
 video.play().catch(()=>{fieldText('loadState',T('클립 파일을 직접 열어 주세요.','Open the clip file directly.'))});
}
function jump(idx){
 if(!ready)return;
 video.pause();pos=fit(Math.round(idx),0,data.nt-1);
 video.currentTime=pos/100+.001;show(pos,true);
}
function force(a,s,k,stride){const o=(s*stride+k)*3;return Math.hypot(a[o],a[o+1],a[o+2])}
function moment(row){
 const w=row*18;
 return [0,6,12].map(i=>Math.hypot(data.wrench[w+i],data.wrench[w+i+1],data.wrench[w+i+2]))
}
function diagram(){
 const c=$('trace'),g=c.getContext('2d'),w=c.width,h=c.height;
 const series=[[],[]];
 for(let r=0;r<data.nt;r++){
  series[0].push(Math.log1p(Math.max(...moment(r))));
  series[1].push(Math.log1p(Math.max(force(data.force,r,0,2),force(data.force,r,1,2))))
 }
 const max=Math.max(.01,...series[0],...series[1]);g.clearRect(0,0,w,h);g.lineWidth=1;
 g.strokeStyle='#31486d';[0,.5,1].forEach(t=>{g.beginPath();g.moveTo(0,(h-9)*t+5);g.lineTo(w,(h-9)*t+5);g.stroke()});
 for(let j=0;j<2;j++){g.strokeStyle=['#70afff','#ffba67'][j];g.lineWidth=3;g.beginPath();
  series[j].forEach((value,i)=>g.lineTo(i*w/(data.nt-1),h-5-value*(h-13)/max));g.stroke()}
}
function soundGraph(s){
 const c=$('pcm'),g=c.getContext('2d'),w=c.width,h=c.height;
 g.clearRect(0,0,w,h);g.fillStyle='#314669';g.fillRect(0,h/2,w,1);
 let peak=0;
 for(let j=0;j<25;j++){
  const v=data.sound[s-24+j]||0,a=v/32768;
  peak=Math.max(peak,v);g.fillStyle='#77b7ff';g.fillRect(j*w/25,(1-a)*h/2,w/25-4,Math.max(.7,a*h))
 }
 fieldText('peak',peak?Math.round(20*Math.log10(peak/32768))+' dBFS':'—');
}

function show(i,repaint=false){
 if(!ready||!data)return;
 i=fit(i,0,data.nt-1);if(i===pos&&!repaint)return;
 pos=i;
 $('taskSync').href='index.html?geometry=stock&scene='+task.code+(ep.demo===0?'&tick='+i:'&contact=1')+'#streams';
 $('taskSync').textContent=ep.demo===0?'이 시점의 일곱 입력 ↗':'대표 시연의 일곱 입력 ↗';
 const is77=mode==='skill'||mode==='skillT',actual=is77||mode==='pad'||mode==='shear',width=actual?32:16,dir=is77?(mode==='skill'?'n':'shear'):mode==='pad'?'n':mode;
 const h=Math.floor(i/5),pair=i*2,region=i*2048,raw=is77?data.pad.read77(i):actual?data.pad.cells.read(i):data.grid.subarray(1536*i,1536*(i+1)),dp=mode==='depth',finger=moment(i),forces=[0,1].map(s=>force(data.force,i,s,2));
 $('taskForceInfo').hidden=!actual;$('oldLegend').hidden=actual;
 let read=null;
 if(actual){
  const z=[0,1].map(s=>SkillForce.stats(raw,s));
  const large=z[0].peak>=z[1].peak?0:1;
  read=manualPoint||{side:large,i:z[large].top};
  const off=(read.side*raw.length/6+read.i)*3;
  fieldText('taskRead',read.i<0?'패드 힘 0 N':(read.side?'오른쪽 ':'왼쪽 ')+(is77?(read.i+1)+'번':(read.i%32+1)+', '+(Math.floor(read.i/32)+1))+'   ·   '+['Fx','Fy','Fz'].map((v,j)=>v+' '+SkillForce.display(raw[off+j],3)).join('   ')+' N');
  fieldText('taskScaleTitle',dir==='n'?'Fz (N)':'전단 (N)');
  $('taskReset').hidden=!manualPoint
 }
 let externalPad=0,self=0,partial=false,totalSites=0;
 for(let s=0;s<2;s++){
  const p=pair+s,surface=data.field.subarray(p*1024,(p+1)*1024),q=fieldMetrics(surface,forces[s]),b=actual?SkillForce.stats(raw,s):sumPad(raw,width,s);
  externalPad+=Number(data.counts[p*4+1]>0);self+=data.counts[p*4];partial||=!data.covered[p];totalSites+=q.count;
  const report=dp?(q.count?fc(q.count)+' / 1024':'0 / 1024'):(b.count+' / '+(is77?77:width*width));
  fieldText('n'+s,report);
  if(actual)SkillForce.draw($('face'+s),raw,s,{kind:is77?'skill':'cells',sites:data.pad.sites,axis:dir,selected:read.side===s?read.i:-1});
  else if(dp)drawField($('face'+s),surface,q,'depth');
  else drawPad($('face'+s),raw,width,s,b,{mode:dir,maxN:8,maxS:8,drawCentroid:false});
  let note=dp?(q.peak*1e6).toFixed(1)+' µm'+(data.width[p]>32?' · '+data.width[p]+'²':''):(actual?(dir==='n'?'ΣFz '+SkillForce.display(b.z):'|ΣT| '+SkillForce.display(b.shear))+' N':b.n.toFixed(2)+' N');
  fieldText('fp'+s,(dp?T('최대 ','Max '):actual?'':T('격자 합력 ','Sum '))+note)
 }
 if(dp)fieldStrip($('legend'),'depth');else tactileStrip($('legend'),8,dir,dir==='n');
 fieldText('low',dir==='n'?'−8 N':'0');fieldText('high',dp?'≥ 250 µm':'≥ 8 N');
 const touching=data.external[i*3]+data.external[i*3+1]+data.external[i*3+2];
 let desc=externalPad===2?T('양쪽 패드에 외부 접촉','External contact at both pads'):externalPad===1?T('한쪽 패드에 외부 접촉','External contact at one pad'):touching?T('손가락 몸체 또는 손바닥에만 외부 접촉','External load only on housing or palm'):self?T('두 패드가 서로 닿음','The two pads touch each other'):T('외부 접촉 없음','No external gripper contact');
 if(partial)desc+=T(' · 안쪽 면 일부 누락',' · Incomplete inner-face support');
 if(self&&touching)desc+=T(' · 패드끼리도 접촉',' · Mutual pad contact');
 fieldText('explain',actual?SkillTracks.detail(data.pad,i,!is77):desc);
 const peak=Math.max(+$('face0').dataset.peak, +$('face1').dataset.peak);
 if(actual&&peak>=100)$('explain').textContent+='  ·  한 '+(is77?'점':'칸')+'의 힘 크기 '+SkillForce.display(peak)+' N (시뮬레이션 피크)';
 fieldText('loadState','영상 '+(h*.05).toFixed(2)+'초  ·  촉각 '+(i*.01).toFixed(2)+'초');$('explain').classList.toggle('warn',dp&&partial||!!touching&&!externalPad);
 $('forces').innerHTML=[T('좌측 패드','Left pad'),T('우측 패드','Right pad'),T('좌측 손가락','Left finger'),T('우측 손가락','Right finger'),T('손바닥','Palm')].map((s,j)=>'<div><span>'+s+'</span><strong>'+[...forces,...finger][j].toFixed(2)+' <i>N</i></strong></div>').join('');
 $('cursor').style.left=(i*100/(data.nt-1))+'%';$('seek').value=i;
 fieldText('clock',(i*.01).toFixed(2)+' / '+((data.nt-1)*.01).toFixed(2)+' s');
 const ir=data.ir.subarray(h*768,h*768+768);thermal($('ir'),ir);
 fieldText('temp',(Math.max(...ir)*.1).toFixed(1)+' °C '+T('최대','max'));
 fieldText('age','t = '+data.pages[h*2+1].toFixed(2)+' s');
 soundGraph(i);
 fieldText('sampleNote',T('분석용 목표 픽셀   A '+data.pixels[h*3]+' · B '+data.pixels[h*3+1]+' · 손목 '+data.pixels[h*3+2]+' · 깊이 '+data.vis[h], 'Target pixels for audit   A '+data.pixels[h*3]+' · B '+data.pixels[h*3+1]+' · wrist '+data.pixels[h*3+2]+' · depth '+data.vis[h]));
}
function csv(){
 if(!data)return;
 const names=['time_s','camera_s','pad_L_N','pad_R_N','finger_L_N','finger_R_N','palm_N','cells_L','cells_R','covered_L','covered_R','extPadL','extPadR','valid_depth_pixels','target_A_px','target_B_px','target_wrist_px','target_depth_px','thermal_s','audioPeak_i16','terminal_predicate'];
 const lines=[names.join(',')];
 for(let i=0;i<data.nt;i++){
  const h=Math.floor(i/5),k=i*8;
  lines.push([(i/100).toFixed(2),(h/20).toFixed(2),force(data.force,i,0,2),force(data.force,i,1,2),...moment(i),
    data.counts[k+3],data.counts[k+7],data.covered[i*2],data.covered[i*2+1],data.counts[k+1],data.counts[k+5],data.valid[h],
    ...data.pixels.subarray(h*3,h*3+3),data.vis[h],data.pages[h*2+1],data.sound[i],data.goal[h]].join(','))
 }
 exportFile('LIBERO-'+ep.tag+'.csv',lines.join('\n')+'\n');
}
function fail(){
 ready=false;buttons(false);fieldText('loadState',T('자료 로딩 실패 · 압축을 모두 푼 뒤 최신 브라우저에서 열어 주세요.','Load failed. Extract the full folder and use a recent browser.'));
}
async function unpack(o){
 const zipped=from64(o.gzip,Uint8Array),source=new Blob([zipped]).stream().pipeThrough(new DecompressionStream('gzip'));
 const buffer=await new Response(source).arrayBuffer();
 let offset=0;
 for(const [k,[dt,n]] of Object.entries(o.spec)){
  const a={'<f4':Float32Array,'<u2':Uint16Array,'<i2':Int16Array,'|u1':Uint8Array}[dt];
  if(!a)throw Error(dt);
  o[k]=new a(buffer,offset,n);offset+=a.BYTES_PER_ELEMENT*n;
 }
 if(offset!==buffer.byteLength)throw Error('Unexpected byte count');
 delete o.gzip;
 return o
}
let mediaReady=false,loadedClip=false;
function resolve(){
 if(!mediaReady||!loadedClip||ready)return;
 ready=true;$('replay').classList.remove('pending');
 buttons(true);$('seek').max=data.nt-1;diagram();fieldText('loadState',T('20 Hz 영상 · 100 Hz 촉각','20 Hz RGB · 100 Hz touch'));
 // Keep discovery of first touch and deliberate no-pad examples honest.
 const rows=data.pad.events,original=data.center;
 const both=[],one=[],hand=[];
 rows.forEach((r,j)=>{
  if(r[0].some(v=>r[1].includes(v)))both.push(j);
  if(r[0].length||r[1].length)one.push(j);
  if(r[2].length||r[3].length)hand.push(j);
 });
 const valid=both.length?both:one.length?one:hand;
 if(valid.length&&!valid.includes(original)){
   data.center=valid[Math.floor(valid.length/2)];
   fieldText('keyRule',both.length?'같은 물체가 양쪽 패드에 닿은 구간에서 골랐다.':one.length?'한쪽 패드에 외부 접촉이 있는 구간에서 골랐다.':'손가락 몸체 또는 손바닥에 외부 접촉이 있는 구간에서 골랐다.')
 }
 const t=params.has('t')&&generation===1?Math.round(Number(params.get('t'))*100):data.center;
 jump(Number.isFinite(t)?t:data.center);
 if(params.get('play')==='1'&&generation===1)play()
}
window.stockReceive=async record=>{
 if(record.tag!==targetTag)return;
 const key=generation;
 try{
  const [series,pad]=await Promise.all([unpack(record),SkillTracks.load('pad_'+record.tag)]);
  if(series.nt!==pad.n)throw Error('시간축 불일치');
  series.pad=pad;
  if(key!==generation)return;
  data=series;loadedClip=true;resolve()
 }catch(e){if(key===generation)fail();console.error(e)}
};
function loadClip(){
 manualPoint=null;const id=++generation;targetTag=ep.tag;video.pause();ready=mediaReady=loadedClip=false;data=null;
 $('replay').classList.add('pending');buttons(false);if(script)script.remove();
 fieldText('loadState',T('센서 기록 여는 중…','Loading recorded signals…'));
 script=document.createElement('script');script.src='data/stock-touch/'+ep.tag+'.js?v='+ep.js_sha.slice(0,10);
 script.onerror=()=>{if(id===generation)fail()};document.head.append(script);
 setVideo(video,$('clip').getAttribute('href'),()=>{if(id!==generation)return;mediaReady=true;resolve()},fail);
}
function select(code,demo=0,scroll=false){
 const t=item(code);if(!t)return;
 task=t;ep=t.episodes.find(x=>x.demo===demo)||t.episodes[0];caseCode=t.code;
 $('cameraCase').value=caseCode;
 selection();cameras();
 if(ep.tag!==targetTag)loadClip();
 else show(pos,true);
 if(scroll)$('focus').scrollIntoView({block:'start'});
}
$('cameraCase').onchange=cameras;$('quick').onchange=()=>select($('quick').value);
$('demo').onchange=()=>select(task.code,Number($('demo').value));
$('search').oninput=$('suiteFilter').onchange=catalog;
$('play').onclick=$('movieButton').onclick=play;
$('sound').onclick=()=>{video.muted=!video.muted;syncButtons()};
$('speed').onchange=()=>video.playbackRate=Number($('speed').value);
$('seek').oninput=()=>jump(Number($('seek').value));
$('first').onclick=()=>jump(data.target_start<0?data.first:data.target_start);
$('center').onclick=()=>jump(data.center);$('plus').onclick=()=>jump(pos+1);$('minus').onclick=()=>jump(pos-1);
$('trialCSV').onclick=csv;
$('traceHit').onclick=e=>jump((data.nt-1)*e.offsetX/e.target.clientWidth);
bind('#fieldMode',id=>{manualPoint=null;mode=id;show(pos,true)});
 $('taskReset').onclick=()=>{manualPoint=null;show(pos,true)};
 for(let j=0;j<2;j++){
  const cv=$('face'+j);
  const pick=n=>{video.pause();manualPoint=n>=0?{side:j,i:n}:null;show(pos,true)};
  cv.onclick=e=>{if(ready&&!$('taskForceInfo').hidden)pick(SkillForce.at(cv,e))};
  cv.onkeydown=e=>{
    if(!ready||$('taskForceInfo').hidden||!['Escape','ArrowRight','ArrowLeft','ArrowUp','ArrowDown'].includes(e.key))return;
    e.preventDefault();const a=mode.startsWith('skill')?data.pad.read77(pos):data.pad.cells.read(pos);
    const i=manualPoint?.side===j?manualPoint.i:SkillForce.stats(a,j).top;
    pick(e.key==='Escape'?-1:SkillForce.move(cv,i,e.key))
  }
 }
 $('taskCsv').onclick=()=>{
  if(!ready)return;video.pause();
  const a=data.pad.read77(pos),rows=['time_s,side,point_1based,x_mm,y_mm,Fx_N,Fy_N,Fz_N'];
  for(let i=0;i<154;i++)rows.push([(pos/100).toFixed(2),i<77?'L':'R',i%77+1,...data.pad.sites[i%77].map(z=>8*z),...a.subarray(i*3,i*3+3)].join(','));
  exportFile(ep.tag+'-'+pos+'-77.csv',rows.join('\n')+'\n')
 };
video.onplay=()=>{syncButtons();cancelAnimationFrame(raf);cycle()};
video.onpause=()=>{syncButtons();cancelAnimationFrame(raf)};
video.onended=()=>{show(data.nt-1,true);syncButtons()};
video.onloadeddata=()=>{video.playbackRate=Number($('speed').value)};
initialize(()=>{
 const filter=$('suiteFilter').value||'all';
 $('suiteFilter').replaceChildren(new Option(T('모든 묶음','All suites'),'all'),...[...new Set(PANEL.catalog.map(r=>r.suite))].map(s=>new Option(s,s)));$('suiteFilter').value=filter;
 selection();cameras();catalog();if(!targetTag)loadClip();else if(ready){show(pos,true);fieldText('loadState',T('20 Hz 영상 · 100 Hz 촉각','20 Hz RGB · 100 Hz touch'))}
})
})();
