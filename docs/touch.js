'use strict';
const vid=$('vid'), DASH='—', timefmt=t=>t.toFixed(3), pairs=['L','R'];
let key='lab',d=null,f=0,mode='n',track=true,side=0,cell=-1,frames=[],S=[],peaks=[],videoToken=0,requestCache,markTime=0;
const plateRead=depthAtlas(SURFACE),fieldOn=()=>lab()&&isField(mode),cellWidth=()=>fieldOn()?32:d.w;
const lab=()=>key==='lab', seconds=i=>Math.round(i*d.dt*1000)/1000,hasDelta=()=>$('delta').checked;
const surfaceForces=from64(SURFACE.forces,Float64Array);
let physical=null,pointStats=[],pointLoads=[],padAngle='oblique',pointAxis='n';
const pointsOn=()=>mode==='skill';
function switchDataset(id,token){
 physical=null;pointStats=[];pointLoads=[];
 $('fmt').value='skillbook77';
 $('pointLegend').hidden=false;
 $('pointScale').replaceChildren();SkillForce.legend($('pointScale'));
 SkillTracks.load(id==='lab'?'stock_lab':'m3l_'+id).then(z=>{
  if(token!==videoToken)return;
  if(!z.read77||(z.samples||z).n!==d.n)throw Error('손끝 시각 불일치');
  physical=z;
  pointStats=Array.from({length:d.n},(_,i)=>[0,1].map(s=>SkillForce.stats(z.read77(i),s)));
  pointLoads=pointStats.map(v=>v.map(s=>s.z));
  if(pointsOn())legends();render()
 }).catch(e=>{if(token!==videoToken)return;console.error(e);$('shapeDesc').textContent='77점 기록을 읽지 못했다. 페이지를 다시 열어 주세요.'})
}
function pointLegend(){
 const p=pointsOn();
 if(p)$('freq').textContent='2 × 77 × 3  ·  '+(lab()?'100':'45.45')+' Hz';
 $('pointLegend').hidden=$('pointChoices').hidden=!p;
 $('scale').parentElement.hidden=p;
 $$('.surface .axis').forEach(e=>e.hidden=p);
 $('delta').parentElement.hidden=lab();
 $('frames').textContent=p?'현재 77점 CSV ↓':'원본 힘 CSV ↓';
 $('series').textContent=p?'77점 합력 기록 CSV ↓':'전체 힘 기록 CSV ↓';
 $('signal').querySelector('[data-id=n]').textContent='각도별 Fz';
 $('signal').querySelector('[data-id=shear]').textContent='각도별 전단';
 if(p){
  $('graphlabel').textContent=(hasDelta()?'시작 대비 ':'')+'패드별 압축력 합 (N)';
  $('padnote').textContent='Fx와 Fy는 패드의 두 전단 성분, Fz는 압축이 양수인 법선 성분이다. 색은 고정 눈금을 따른다. CSV와 전송 배열에는 원래 값이 저장된다.';
  $('pointKey').textContent=(hasDelta()?'Δ ':'')+(pointAxis==='n'?'Fz':'전단')+' (N)';
 }
}
function vectorsOnPoints(){
 if(!physical){
  for(let i=0;i<2;i++){
   const cv=$('pad'+i);
   cv.getContext('2d').clearRect(0,0,cv.width,cv.height);
   $('force'+i).textContent='—';$('meta'+i).textContent='';
  }
  $('shapeDesc').textContent='77점 기록을 불러오는 중';$('cell').replaceChildren();return
 }
 const raw=physical.read77(f),a=hasDelta()?raw.map((x,j)=>x-physical.xyz77[j]):raw;
 const stats=[0,1].map(s=>SkillForce.stats(a,s));
 if(track){side=stats[1].peak>stats[0].peak?1:0;cell=stats[side].top}
 for(let i=0;i<2;i++){
   const z=stats[i],norm=pointAxis==='n',dd=hasDelta()?'Δ ':'';
   SkillForce.draw($('pad'+i),a,i,{kind:'skill',axis:pointAxis,sites:physical.sites,pin:!lab(),selected:i===side?cell:-1,oblique:padAngle==='oblique',vectors:$('detailVectors').checked});
   $('force'+i).textContent=dd+(norm?'ΣFz ':'|ΣT| ')+SkillForce.display(norm?z.z:z.shear)+' N';
   $('meta'+i).innerHTML='<span>활성 '+z.count+'/77</span><span>'+(hasDelta()?'현재 ΣFz '+SkillForce.display(pointStats[f][i].z):norm?'|ΣT| '+SkillForce.display(z.shear):'ΣFz '+SkillForce.display(z.z))+' N</span>'
 }
 const k=(side*77+Math.max(0,cell))*3,zz=physical.sites[Math.max(0,cell)];
 const from=(lab()?'패드 접촉점':'충돌 칸 중심')+' → 가까운 세 점';
 $('shapeDesc').textContent=(hasDelta()?'시작 시점에서 변한 힘을 표시한다. ':'')+(lab()?SkillTracks.detail(physical.samples,f)+'  ·  ':'핀을 쥐고 시작한다. ')+from+'. '+(padAngle==='front'?'화살표는 Fx와 Fy를 표시한다.':'화살표는 Fx·Fy·Fz를 함께 표시한다.');
 $('strong').textContent=track?'✓ 최대 힘 추적 중':'최대 힘 따라가기';$('strong').setAttribute('aria-pressed',String(track));
 const title=cell<0?'활성점 없음':(side?'오른쪽 ':'왼쪽 ')+(cell+1)+'번';
 const uv=cell<0?'':(zz[0]*(lab()?8:11)).toFixed(2)+', '+(zz[1]*(lab()?8:18.75)).toFixed(2)+' mm';
 $('cell').innerHTML='<div class="celltitle"><span>'+title+'</span><span>'+uv+'</span></div><div class="cellvalues">'+['Fx','Fy','Fz'].map((label,i)=>'<div><span>'+(hasDelta()?'Δ ':'')+label+'</span><b>'+SkillForce.display(cell<0?0:a[k+i],3)+' N</b></div>').join('')+'</div>';
 $('pointLine').textContent=(hasDelta()?'Δ ':'')+title+'   ·   '+['Fx','Fy','Fz'].map((z,i)=>z+' '+SkillForce.display(cell<0?0:a[k+i],3)).join('   ')+' N'
}
function pointCSV(series){
 if(!physical)return '';
 const lines=[series?'time_s,frame,side,Fx_N,Fy_N,Fz_N,nonzero_points':'time_s,frame,side,point_1based,x_mm,y_mm,Fx_N,Fy_N,Fz_N'];
 for(let j=series?0:f;j<=(series?d.n-1:f);j++)for(let b=0;b<2;b++){
  const common=[seconds(j),j,pairs[b]],q=physical.read77(j);
  if(series){const z=pointStats[j][b];lines.push([...common,z.x,z.y,z.z,z.count].join(','))}
  else for(let n=0;n<77;n++){
   const k=3*(77*b+n),xy=physical.sites[n];lines.push([...common,n+1,xy[0]*(lab()?8:11),xy[1]*(lab()?8:18.75),...q.subarray(k,k+3)].join(','))
  }
 }
 return lines.join('\n')+'\n'
}

function loads(entry){
  const q=from64(entry.selector,Float32Array);
  return Array.from({length:entry.n},(_,j)=>[q[2*j],q[2*j+1]])
}
const isPlate=fmt=>fmt==='imprint'||fmt==='load32',surfacePeaks=loads(SURFACE);
function unpack(entry){
  const {n,w}=entry,idx=from64(entry.index,Uint16Array),values=from64(entry.values,Float32Array),count=from64(entry.count,Uint16Array);
  let j=0,a=[];
  for(let i=0;i<n;i++){
    let row=new Float32Array(6*w*w);
    for(let k=0;k<count[i];k++,j++)row.set(values.subarray(j*3,j*3+3),idx[j]*3);
    a.push(row)
  }
  if(j!==idx.length||j*3!==values.length)throw Error('Invalid trace length');
  return a
}
function scene(id){
  vid.pause();const tag=++videoToken;
  key=id;mode='skill';d=TOUCH[key];if(!d)throw Error('Unknown trace');
  frames=unpack(d);S=frames.map((a)=>[sumPad(a,d.w),sumPad(a,d.w,1)]);
  peaks=loads(d);
  Array.from($('fmt').options).forEach(o=>{if(isPlate(o.value))o.disabled=o.hidden=!lab()});
  if(lab())$('fmt').value='imprint';
  else if(isPlate($('fmt').value))$('fmt').value='map';
  $('seek').max=d.n-1;
  track=true;cell=-1;side=0;f=lab()?645:Math.floor(d.n/2);switchDataset(key,tag);
  $('delta').checked=false;$('speed').value=lab()?'1':'0.25';$('clip').value=key;
  vid.muted=true;$('sound').hidden=!lab();
  vid.removeAttribute('poster');
  setVideo(vid,'media/'+d.video,()=>{
    if(tag!==videoToken)return;
    syncVideo();vid.playbackRate=+$('speed').value
  },()=>{if(tag===videoToken)$('watermark').textContent=T('비디오 없음 · 센서 기록만 표시','Video unavailable · trace only')});
  staticWords();render();
  const ref=$('physicalLink');
  ref.href='index.html?scene='+key+'&tick='+f+'&geometry=stock#streams';
  ref.textContent=T('패드 격자에서 힘 읽기 ↗','Read forces on the pad grid ↗');
}
function staticWords(){
  document.title=T('손끝에 걸리는 힘','Forces at the fingertips')+' · Sensor Skillbook';
  $('scenario').textContent=lab()?T('시료 옮기기','Sample transfer'):'M3L · Insertion-v0';
  $('rate').textContent=lab()?'MuJoCo  ·  20 fps':'Camera 0  ·  45.45 fps';
  $('freq').textContent='2 × '+d.w+'²   ·   '+(lab()?'100':'45.45')+' Hz';
  $('marker').textContent=lab()?T('촉각 전송','Touch delivered'):T('비교 제어기 시점','Comparator probes');
  $('controller').textContent=lab()?T('이전 시연에서 제어기는 3.90초와 4.30초에 기존 지도를 받았다. 77점은 저장된 접촉에서 다시 계산했다. 첫 관측 직후 손가락이 닿기 시작하고, 두 번째 관측에서 양쪽 압축력을 확인한다.','The E controller received two map pairs at 3.90 s and 4.30 s. Contact starts just after the first check. The second confirms bilateral loading.'):T('여기서 재생하는 한 시점 RGB 제어기는 촉각을 사용하지 않았다. 별도 재시도 제어기는 71·81번째 동작 직후의 전단력 변화를 확인한다.','This one-view RGB controller did not use touch. A separate retry controller compared changes in shear after steps 71 and 81.');
  $('explain').textContent=lab()?T('버튼을 누르는 구간에서는 손가락 안쪽끼리 닿아 힘이 생긴다. 접촉 상대 표시는 사후 판독용이며 정책 입력에 포함하지 않았다.','During dispensing, the pads touch each other. The contact partner is marked for analysis only and was hidden from the policy.'):T('원본은 각도에 따라 힘을 모은다. 패드 충돌 칸과 비교하려면 아래 링크를 이용한다. 실패 기록은 첫 시도의 107단계가 끝날 때까지 삽입하지 못한 경우다.','The map initially shows change from preload. Headline totals remain absolute. A miss means the 107-step first attempt ended without a successful insertion.');
  const ko=lab()?['처음','접촉 시작','잡기 확인','이동','놓기','버튼 누름']:['시작','하강','측정 1','측정 2','결과'];
  const enWords=lab()?['Start','Contact','Grip check','Transfer','Release','Press']:['Start','Descent','Probe 1','Probe 2','Outcome'];
  $('chapters').replaceChildren();
  d.times.forEach((j,i)=>{
    let b=document.createElement('button'),time=document.createElement('span');time.className='mono';time.textContent=seconds(j).toFixed(2)+'s';
    b.append(time,T(ko[i],enWords[i]));b.onclick=()=>seek(j);$('chapters').append(b)
  });
  for(let b of $$('#signal button')){
    b.hidden=!lab()&&isField(b.dataset.id);
    if(b.dataset.id==='n')b.textContent=lab()?T('원본 점','Raw points'):T('압축력','Normal')
  }
  $('delta').parentElement.hidden=lab();$('fieldsOut').hidden=!lab();
  pressed('#signal',mode);buttons();legends()
}
function legends(){
  pointLegend();if(pointsOn())return;
  $('freq').textContent='2 × '+cellWidth()+'²   ·   '+(lab()?'100':'45.45')+' Hz';
  $('shapeDesc').textContent=lab()?T('손끝의 총 압축력은 위 숫자로, 표면에서 눌린 위치는 색으로 표시한다.','The headline reports total pad load. Color shows where the fingertip is indented.'):'';
  $('shapeDesc').hidden=false;
  if(fieldOn()){
    const dp=mode==='depth';
    $('lower').textContent=dp?T('겹침 깊이  0','Depth  0'):T('칸당 하중  0','Cell load  0');
    $('upper').textContent=dp?'250 µm':'32 mN';
    fieldStrip($('scale'),mode);
    $('graphlabel').textContent=T('손가락별 압축력 합 (N)','Normal load per pad (N)');
    $('padnote').textContent=T('한 칸은 0.5 × 0.5 mm다. 깊이는 물체와 표면이 겹친 거리다. 하중은 이 거리에 비례해 합력을 분배한 추정치다. 깊이 색에는 작은 변화를 보기 위해 제곱근에 가까운 눈금을 썼다.','Cells measure 0.5 × 0.5 mm. Depth comes from geometric overlap. Load is estimated in proportion to this depth. A near square-root scale makes small depths visible.');
    return
  }
  if(lab())$('shapeDesc').textContent=T('원본 touch_grid는 계산에 사용된 접촉점에만 힘을 기록한다. 흰 원은 압축력 중심, 화살표는 전단력의 방향이다.','Raw touch_grid places force only in the cells hit by solver points. Rings mark normal centroids, arrows show shear directions.');

  const sign=mode==='n'&&hasDelta(),max=limit(),mag=mode==='n'?T('압축','Normal'):T('전단','Shear');
  $('lower').textContent=(hasDelta()?'Δ ':'')+mag+'   '+(sign?'−'+max:'0');
  $('upper').textContent=(sign?'+':'')+max+' N';
  tactileStrip($('scale'),max,mode,sign);
  $('graphlabel').textContent=(hasDelta()?'Δ ':'')+T('손가락별 압축력 합 (N)','Normal load per pad (N)');
  $('padnote').textContent=T('U·V는 센서 표면의 두 방향, N은 면을 누르는 방향이다. 흰 원은 압축력 중심, 화살표는 강한 전단력의 방향이다. 색은 제곱근 눈금이며 표시 범위 밖의 값은 끝 색으로 보인다. 표와 내려받는 값은 절대값이다.','U and V span each sensor plane. N is normal compression. A ring marks its center and arrows show the strongest shear directions. Square-root colors clip at the scale limits. Tables and exports retain absolute readings.');
}
function limit(){return mode==='n'?(hasDelta()&&!lab()?2:d.maxN):lab()?d.maxS:(key==='20101'?5:.4)}
function buttons(){
  const stopped=vid.paused;
  $('play').textContent=stopped?(vid.ended||d&&f===d.n-1?T('↻ 다시','↻ Replay'):T('▶ 재생','▶ Play')):T('Ⅱ 정지','Ⅱ Pause');
  $('stageplay').firstElementChild.textContent=stopped?'▶':'Ⅱ';$('stageplay').parentElement.classList.toggle('playing',!stopped);
  $('sound').textContent=vid.muted?T('소리 켜기','Unmute'):T('소리 끄기','Mute');
  $('sound').setAttribute('aria-pressed',!vid.muted);
  $('prev').disabled=!f;$('next').disabled=d&&f===d.n-1
}
function showMesh(){
  const a=[plateRead(f,0),plateRead(f,1)],z=a.map((m,s)=>fieldMetrics(m,S[f][s].n));
  for(let i=0;i<2;i++){
    const q=z[i];
    drawField($('pad'+i),a[i],q,mode,!track&&side===i?cell:-1);
    $('force'+i).textContent=forceText(S[f][i].n,2)+' N';
    $('meta'+i).innerHTML='<span>'+T('활성 ','Cells ')+q.count+'/1024</span><span>'+q.area.toFixed(2)+' mm²</span>'
  }
  if(track){side=+(z[1].peak>z[0].peak);cell=z[side].best}
  $('strong').textContent=track?T('✓ 최대 깊이 추적 중','✓ Tracking deepest'):T('최대 깊이 따라가기','Track deepest');
  $('strong').setAttribute('aria-pressed',track);
  let value=cell<0?0:a[side][cell],q=z[side];
  const label=cell<0?T('접촉 없음','No contact'):pairs[side]+' ['+Math.floor(cell/32)+', '+cell%32+']';
  $('cell').innerHTML='<div class="celltitle"><span>'+label+'</span><span>0.5 × 0.5 mm</span></div><div class="cellvalues">'+[T('겹침 깊이','Overlap'),T('추정 하중','Est. load'),T('해당 면의 깊이 최댓값','Pad maximum')].map((l,i)=>'<div><small>'+l+'</small><b>'+forceText([value*1e6,value*q.gain*1e3,q.peak*1e6][i],i===1?3:2)+(i===1?' mN':' µm')+'</b></div>').join('')+'</div>';
  let physical=mode==='depth'?T('표면 눌림 · MuJoCo 3.9','Imprint · MuJoCo 3.9'):T('추정 하중 · 깊이 비례 분배','Estimated load · Depth-weighted');
  let desc=d.mode[f]===2?T('원통형 시료가 닿은 면을 따라 띠 모양이 생긴다.','The cylindrical wall creates a strip along the gripping face.'):d.mode[f]===1?T('두 패드끼리 맞닿아 넓고 얕은 접촉이 생긴다.','The closed pads produce broad, shallow self-contact.'):T('패드에 닿은 물체가 없다.','Neither pad touches an object.');
  $('shapeDesc').innerHTML='<strong>'+physical+'</strong><span>'+desc+'</span><span class="descPeak">'+T('최대 깊이 ','Peak ')+forceText(Math.max(z[0].peak,z[1].peak)*1e6,2)+' µm</span>';
}
function drawSurface(){
  if(pointsOn()){vectorsOnPoints();return}
  if(fieldOn()){showMesh();return}

  for(let i=0;i<2;i++){
    const z=S[f][i];
    drawPad($('pad'+i),frames[f],d.w,i,z,{mode,baseline:hasDelta()?frames[0]:null,maxN:limit(),maxS:mode==='shear'?limit():d.maxS,selected:!track&&side===i?cell:-1});
    const delta=z.n-S[0][i].n;
    const a=hasDelta()?z.u-S[0][i].u:z.u,b=hasDelta()?z.v-S[0][i].v:z.v;
    $('force'+i).textContent=mode==='shear'?(hasDelta()?'|ΔΣT| ':'|ΣT| ')+forceText(Math.hypot(a,b),2)+' N':lab()?forceText(z.n,2)+' N':(hasDelta()?'Δ '+(delta>=0?'+':'')+forceText(delta,2)+' N':forceText(z.n,2)+' N');
    $('meta'+i).innerHTML='<span>'+T('활성 ','Cells ')+z.count+'/'+(d.w*d.w)+'</span><span>Σ Fᵤᵥ '+forceText(Math.hypot(z.u,z.v),2)+' N</span>';
  }
  if(!lab()){
    const dims=[];
    for(let i=0;i<2;i++){
      const cols=new Set(),rows=new Set();let count=0;
      for(let n=0;n<1024;n++)if(frames[f][(i*1024+n)*3+2]>1e-6){cols.add(n%32);rows.add(n>>5);count++}
      const sum=S[f][i].n,delta=sum-S[0][i].n;
      $('meta'+i).innerHTML='<span>접촉 '+count+'칸</span><span>'+(hasDelta()?'현재 합 '+forceText(sum,2):'처음보다 '+(delta>0?'+':'')+forceText(delta,2))+' N</span>';
      dims.push(cols.size+'열 × '+rows.size+'행')
    }
    const note=mode==='shear'?(hasDelta()?'위 숫자는 전단 합력 변화의 크기다. 색은 각 칸의 전단력 변화량이다.':'위 숫자는 전단 합력의 크기다. 색은 칸마다 전단력의 크기를 나타낸다.'):hasDelta()?'위 숫자는 처음과 비교한 압축력 합의 변화다. 각 칸의 색은 '+(mode==='shear'?'전단력 변화의 크기다.':'압축력의 증감을 나타낸다.'):'위 숫자는 현재 압축력의 합이다. 색은 한 칸의 '+(mode==='shear'?'전단력 크기다.':'압축력이다.');
    $('shapeDesc').innerHTML='<strong>실제로 힘이 잡힌 범위</strong><span>왼손 '+dims[0]+', 오른손 '+dims[1]+'. '+note+'</span><span>원본은 접촉 방향을 32×32칸으로 나눈다. 흰 원은 압축력 중심, 화살표는 전단 방향이다.</span>';
  }
  if(track){
    let best=-1;
    for(let i=0;i<2;i++){
      let loc=S[f][i].cell;
      if(loc<0)continue;
      let j=(i*d.w*d.w+loc)*3,n=Math.hypot(...frames[f].subarray(j,j+3));
      if(n>best){side=i;cell=loc;best=n}
    }
    if(best<0){side=0;cell=-1}
  }
  $('strong').textContent=track?T('✓ 최대 힘 추적 중','✓ Tracking peak'):T('최대 힘 따라가기','Track strongest');
  $('strong').setAttribute('aria-pressed',track);
  const base=(side*d.w*d.w+Math.max(0,cell))*3,z=S[f][side];
  const pos=z.valid?'('+forceText(z.x,2)+', '+forceText(z.y,2)+')':DASH;
  $('cell').innerHTML='<div class="celltitle"><span>'+(cell<0?T('전체 0 N','All zero'):pairs[side]+' ['+Math.floor(cell/d.w)+', '+cell%d.w+']')+'</span><span>CoP '+pairs[side]+' '+pos+'</span></div><div class="cellvalues">'+[T('U · 전단','U · Shear'),T('V · 전단','V · Shear'),T('N · 압축','N · Normal')].map((l,i)=>'<div><small>'+l+'</small><b>'+forceText(frames[f][base+i],4)+' N</b></div>').join('')+'</div>';
}
function plot(){
  const canvas=$('trace'),b=canvas.getBoundingClientRect(),r=fit(window.devicePixelRatio,1,3),w=b.width,h=b.height;
  if(w<1)return;
  canvas.width=Math.round(r*w);canvas.height=Math.round(r*h);
  const g=canvas.getContext('2d');g.scale(r,r);
  const stream=pointsOn()&&physical?pointLoads:peaks;
  const x=i=>i*w/(d.n-1),v=(i,s)=>stream[i][s]-(hasDelta()?stream[0][s]:0);
  let high=Number.NEGATIVE_INFINITY,low=Number.POSITIVE_INFINITY;
  for(let i=0;i<d.n;i++)for(let s=0;s<2;s++){let u=v(i,s);high=Math.max(high,u);low=Math.min(low,u)}
  if(lab()||hasDelta()){low=Math.min(low,0);high=Math.max(high,0)}
  const y=z=>h-11-(z-low)/Math.max(.0001,high-low)*(h-25);
  for(let val of [low,(low+high)/2,high]){
    const p=y(val);g.beginPath();g.moveTo(0,p);g.lineTo(w,p);g.strokeStyle='#dce7e5';g.lineWidth=1;g.stroke()
  }
  for(let i of lab()?d.req:d.probe){
    const u=x(i);g.strokeStyle='#445fa6a0';g.lineWidth=1;g.beginPath();g.moveTo(u,7);g.lineTo(u,h-6);g.stroke();
    g.save();g.fillStyle='#3b629d';g.translate(u,7);g.rotate(Math.PI/4);g.fillRect(-3,-3,6,6);g.restore()
  }
  for(let s=0;s<2;s++){
    g.strokeStyle=s?'#b6581f':'#007869';g.lineWidth=s?1.65:2.25;g.setLineDash(s?[5,3]:[]);
    g.beginPath();for(let i=0;i<d.n;i++){const a=x(i),c=y(v(i,s));if(i)g.lineTo(a,c);else g.moveTo(a,c)}g.stroke()
  }
  g.setLineDash([]);g.font='11px SFMono-Regular,Menlo,monospace';
  for(let val of [low,high]){
    const a=forceText(val,lab()?1:2),k=g.measureText(a).width;g.fillStyle='#ffffffee';g.fillRect(0,y(val)-8,k+7,16);g.fillStyle='#546b6d';g.fillText(a,3,y(val)+4)
  }
  g.strokeStyle='#173338';g.lineWidth=1.5;g.beginPath();g.moveTo(x(f),1);g.lineTo(x(f),h-1);g.stroke();
  for(let s=0;s<2;s++){
    g.beginPath();g.fillStyle=s?'#ac521e':'#007869';g.arc(x(f),y(v(f,s)),4,0,Math.PI*2);g.fill();g.lineWidth=1;g.strokeStyle='#fff';g.stroke()
  }
}
function status(){
  $('physicalLink').href='index.html?scene='+key+'&tick='+f+'&geometry=stock#streams';
  $('timer').textContent=timefmt(seconds(f))+' / '+timefmt(seconds(d.n-1))+' s  ·  #'+f;
  $('watermark').textContent=lab()?'Lab  /  MuJoCo · '+(Math.floor(f/5)*.05).toFixed(2)+' s':'M3L  /  '+key+' · '+timefmt(seconds(f))+' s';
  let use=d.req.includes(f);
  $('state').textContent=lab()?[T('두 패드가 떨어져 있음','Clear pads'),T('패드끼리 접촉','Pad-to-pad contact'),T('패드와 물체가 접촉','Pad–object contact'),T('혼합 접촉','Mixed contact')][d.mode[f]]:
    f===d.n-1?(key==='20101'?T('삽입 성공','Inserted'):T('첫 시도 종료 · 미삽입','Attempt ended · missed')):f<=40?T('물체를 쥔 채 정렬','Aligning under preload'):T('삽입 시도','Insertion attempt');
  $('sent').classList.toggle('used',use);
  $('sent').textContent=use?T('기존 기록 · 촉각 전송','E received both maps'):lab()?T('기록에만 저장','Recorder only'):d.probe.includes(f)?T('재시도 비교 시점','Retry comparator probe'):T('기록에만 저장','Recorder only');
  $$('#chapters button').forEach((el,i)=>el.classList.toggle('current',f>=d.times[i]&&(d.times[i+1]==null||f<d.times[i+1])));
  $('seek').value=f;$('seek').setAttribute('aria-valuetext',timefmt(seconds(f))+' s');
  buttons()
}
function render(){
  status();drawSurface();plot();preview()
}
function syncVideo(){
  const frame=Math.floor(seconds(f)*d.fps+1e-7);
  if(vid.readyState>=1)vid.currentTime=Math.min(vid.duration-1e-5,(frame+.08)/d.fps)
}
function seek(i){
  vid.pause();f=fit(Math.round(i),0,d.n-1);syncVideo();render()
}
function loop(){
  if(vid.paused)return;
  const j=fit(Math.floor(vid.currentTime/d.dt+1e-5),0,d.n-1);
  if(j!==f){f=j;render()}
  markTime=requestAnimationFrame(loop)
}
function toggle(){
  if(vid.paused){
    if(f===d.n-1)seek(0);
    if(vid.readyState>=1)vid.currentTime=Math.min(vid.duration-.001,seconds(f)+.00001);
    vid.play().catch(e=>{if(e.name!=='AbortError')$('watermark').textContent=T('비디오를 직접 열어 주세요','Open the local MP4 file')})
  }else vid.pause()
}
function preview(){
  const select=$('rule').value,fmt=$('fmt').value,ms=+$('hist').value,k=+$('howmany').value;
  $('hist').disabled=select==='latest';$('howmany').disabled=select==='latest'||select==='all';
  let first=select==='latest'?f:Math.max(0,f-Math.ceil(ms/(d.dt*1000))+1);
  const points=fmt==='skillbook77';
  for(const el of [$('array'),$('meta'),$('frames'),$('series')])el.disabled=!physical&&(points||pointsOn());
  if(points&&!physical){$('amount').textContent='—';$('picked').textContent='기록을 불러오는 중';$('a_rows').replaceChildren();return}
  const ids=timeRule(select,(points?pointLoads:isPlate(fmt)?surfacePeaks:peaks).slice(first,f+1),k).map(v=>v+first);
  const w=points?77:fmt==='map'?d.w:fmt==='summary'?0:isPlate(fmt)?32:Number(fmt.substring(4)),sh=points?[2,77,3]:fmt==='imprint'?[2,32,32]:w?[2,w,w,3]:[2,6];
  if(select!=='latest')sh.unshift(ids.length);
  const size=sh.reduce((a,b)=>a*b,4);
  let touch={format:fmt,select};
  if(select!=='latest')touch.window_ms=ms;
  if(select!=='latest'&&select!=='all')touch.k=k;
  const rules={
    latest:T('현재 시점의 관측 한 쌍을 보낸다.','Send the most recent pair of pad readings.'),
    all:T('시작 경계는 제외하고 현재까지의 모든 관측을 보낸다.','Return every sample in the window, excluding the left boundary.'),
    peak:T('시간을 K개 구간으로 나눠 양쪽 중 더 큰 압축력이 최대인 시점을 각 구간에서 한 번 고른다.','Split the history in K blocks. In each block pick the sample with the largest load on either finger.'),
    uniform:T('관측 순서를 같은 길이로 나누고 각 구간의 중앙을 고른다. 현재 시점이 빠질 수 있다.','Pick the center of each equal interval in sample order. This can skip the newest frame.'),
    event:T('두 패드 모두 0.20 N 이상이면 접촉, 한쪽이라도 0.10 N 이하면 해제로 본다. 구간 시작은 비접촉으로 가정한다. 남는 자리는 최근 값부터 채운다.','Start each window open. Mark contact above or at 0.20 N on both sides, and release at or below 0.10 N on either side. Fill spare slots with recent samples.')
  };
  $('ruletext').textContent=rules[select];
  $('amount').textContent=formatNum(size)+' B';
  $('shape').textContent='float32  ·  '+sh.join(' × ');
  const role=points?'좌우 77점의 Fx, Fy, Fz (N)':fmt==='imprint'?T('왼쪽부터 표면 깊이 (m)','L then R, overlap (m)'):fmt==='load32'?T('왼쪽부터 추정 하중 (N)','L then R, inferred (N)'):w?T('왼쪽부터 U, V, N','L then R, U/V/N'):T('힘 3축, 중심 2축, 유효 여부','3 forces, centroid, validity');
  $('picked').textContent=T((f-first+1)+'개 중 '+ids.length+'개 선택',ids.length+' of '+(f-first+1)+' samples')+'  ·  '+role;
  $('json').textContent=JSON.stringify({skill:'feel_contact',touch});
  if(!vid.paused&&ids.length>8){
    $('a_rows').innerHTML='<tr><td colspan="4">'+T('일시 정지하면 목록 표시','Pause to see all rows')+'</td></tr>'
  }else{
    $('a_rows').innerHTML=ids.map(j=>'<tr><td><button data-time="'+j+'">'+timefmt(seconds(j))+'</button></td><td>'+forceText(points?pointLoads[j][0]:S[j][0].n)+'</td><td>'+forceText(points?pointLoads[j][1]:S[j][1].n)+'</td><td>'+Math.round((f-j)*d.dt*1000)+' ms</td></tr>').join('')
  }
  requestCache={ids,w,sh,size,touch,at:f}
}
function makePayload(cfg){
  let {ids,w,sh,size,touch,at}=cfg;
  const data=new Float32Array(size/4);
  let off=0;
  for(let j of ids){
    if(touch.format==='skillbook77'){data.set(physical.read77(j),off);off+=462}
    else if(touch.format==='imprint'){
      for(let s=0;s<2;s++){data.set(plateRead(j,s),off);off+=1024}
    }else if(touch.format==='load32'){
      for(let s=0;s<2;s++){
        let mat=plateRead(j,s),total=mat.reduce((v,q)=>v+q,0),start=6*j+3*s;
        if(total>0){
          for(let i=0;i<1024;i++){
            let fraction=mat[i]/total;
            for(let axis=0;axis<3;axis++)data[off++]=fraction*surfaceForces[start+axis]
          }
        }else off+=3072;
      }
    }else if(!w){
      for(let q of S[j]){data.set([q.u,q.v,q.n,q.x,q.y,q.valid],off);off+=6}
    }else if(w===d.w){data.set(frames[j],off);off+=frames[j].length}
    else {
      let row=new Float64Array(6*w*w),factor=d.w/w;
      for(let a=0;a<2;a++)for(let r=0;r<d.w;r++)for(let c=0;c<d.w;c++){
        let z=3*(a*w*w+Math.floor(r/factor)*w+Math.floor(c/factor));
        for(let u=0;u<3;u++)row[z+u]+=frames[j][3*(a*d.w*d.w+r*d.w+c)+u]
      }
      data.set(row,off);off+=row.length
    }
  }
  if(off!==data.length)throw Error('Invalid payload length');
  let meta={trace:key,simulation_s:seconds(at),request:{skill:'feel_contact',touch},dtype:'float32',shape:sh,raw_bytes:size,
    sample_times_s:ids.map(seconds),age_s:seconds(at-ids.at(-1)),side_order:['L','R'],
    fields:w?['U_N','V_N','normal_N']:['U_N','V_N','normal_N','centroid_u','centroid_v','centroid_valid'],
    layout:(touch.select==='latest'?'':'time,')+(w?'side,row(+V),column(+U),axis':'side,field'),
    note:'Offline diagnostic. Simulated forces in N. Centroid coordinates normalized to [-1,1]. The viewer uses absolute readings even in delta mode.'};
  if(touch.format==='skillbook77'){
    meta.fields=['Fx','Fy','Fz'];meta.layout=(touch.select==='latest'?'':'time,')+'side,point,axis';
    meta.units='N';meta.sites_normalized=physical.sites;meta.span_mm=lab()?[16,16]:[22,37.5];
    meta.note='Archived Sensor Skillbook projection. Signed local force components. Delta display does not change data.';
  }
  if(touch.format==='imprint'){
    meta.fields=['depth_m'];meta.layout=(touch.select==='latest'?'':'time,')+'side,row(+V),column(+U)';
    meta.note='Geometric overlap of the MuJoCo 3.9 virtual plate in metres. Offline sensor reference. No calibrated indentation.';
  }
  if(touch.format==='load32')meta.note='Estimated N per cell, proportional to the measured geometric overlap of the MuJoCo 3.9 virtual plate. Torque is not conserved.';
  if(isPlate(touch.format)){meta.cell_pitch_m=.0005;meta.online='Lab analytic signed-distance adapter at 100 Hz. Compare tolerances in surface_online.json.'}
  return {data,meta}
}
function npy(data,shape){
  const text="{'descr': '<f4', 'fortran_order': False, 'shape': ("+shape.join(', ')+",), }";
  const s=text+' '.repeat((64-(11+text.length)%64)%64)+'\n';
  let body=new Uint8Array(10+s.length+data.byteLength);
  body.set([147,78,85,77,80,89,1,0,s.length&255,s.length>>8]);
  body.set(new TextEncoder().encode(s),10);
  body.set(new Uint8Array(data.buffer,data.byteOffset,data.byteLength),10+s.length);
  return body;
}
function totalCSV(){
  if(pointsOn())return pointCSV(true);
  const a=['time_s,frame,side,U_N,V_N,normal_N,cop_u,cop_v,valid,nonzero_cells,controller_delivery'];
  for(let i=0;i<d.n;i++)for(let b=0;b<2;b++){
    const x=S[i][b];a.push([seconds(i),i,pairs[b],x.u,x.v,x.n,x.x,x.y,x.valid,x.count,+d.req.includes(i)].join(','))
  }
  return a.join('\n')+'\n'
}
function frameCSV(){
  if(pointsOn())return pointCSV(false);
  const a=['time_s,frame,side,row_v,column_u,U_N,V_N,normal_N'];
  for(let j=0;j<2*d.w*d.w;j++)a.push([seconds(f),f,pairs[+(j>=d.w*d.w)],Math.floor(j/d.w)%d.w,j%d.w,...frames[f].subarray(3*j,3*j+3)].join(','));
  return a.join('\n')+'\n'
}
function initTouch(){
  const q=new URLSearchParams(location.search).get('clip');
  scene(Object.hasOwn(TOUCH,q)?q:'lab');
  $('clip').onchange=e=>scene(e.target.value);
  $('play').onclick=$('stageplay').onclick=toggle;
  $('sound').onclick=()=>{vid.muted=!vid.muted;buttons()};
  $('speed').onchange=e=>{vid.playbackRate=Number(e.target.value)};
  vid.onplay=()=>{buttons();cancelAnimationFrame(markTime);loop()};
  vid.onpause=()=>{buttons();preview()};
  vid.onended=()=>{f=d.n-1;render()};
  $('seek').oninput=e=>seek(Number(e.target.value));
  $('next').onclick=()=>seek(f+1);$('prev').onclick=()=>seek(f-1);
  $('trace').onpointerdown=e=>{let b=e.target.getBoundingClientRect();seek((e.clientX-b.left)/b.width*(d.n-1))};
  $('trace').onpointermove=e=>{if(e.buttons===1&&e.pointerType==='mouse')$('trace').onpointerdown(e)};
  bind('#signal',v=>{track=true;cell=-1;mode=v;legends();render()});
  bind('#pointAxis',v=>{pointAxis=v;legends();drawSurface()});
  bind('#pointView',v=>{padAngle=v;drawSurface()});
  $('detailVectors').onchange=drawSurface;
  $('delta').onchange=()=>{legends();render()};
  for(let b=0;b<2;b++){
    const c=$('pad'+b);
    function pin(i){vid.pause();side=b;track=i<0;cell=i;drawSurface()}
    c.onpointerdown=e=>pin(pointsOn()?SkillForce.at(c,e):padPointer(c,cellWidth(),e));
    c.onpointermove=e=>{if(e.pointerType==='mouse'&&e.buttons===1)pin(pointsOn()?SkillForce.at(c,e):padPointer(c,cellWidth(),e))};
    c.onkeydown=e=>{
      if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Enter','Escape'].includes(e.key))return;
      e.preventDefault();if(e.key==='Escape'){track=true;drawSurface();return}
      if(pointsOn()){if(physical)pin(SkillForce.move(c,side===b?cell:pointStats[f][b].top,e.key));return}
      let w=cellWidth(),a=(!track&&side===b)?cell:Math.max(0,fieldOn()?fieldMetrics(plateRead(f,b),0).best:S[f][b].cell),x=a%w,y=Math.floor(a/w);
      x+=(e.key==='ArrowRight')-(e.key==='ArrowLeft');y+=(e.key==='ArrowUp')-(e.key==='ArrowDown');
      pin(fit(y,0,w-1)*w+fit(x,0,w-1))
    };
  }
  $('strong').onclick=()=>{track=true;drawSurface()};
  for(let id of ['hist','howmany','rule','fmt'])$(id).onchange=preview;
  $('a_rows').onclick=e=>{if(e.target.dataset.time!=null)seek(+e.target.dataset.time)};
  $('savefield').onclick=()=>{
    const a=new Float32Array(2048);a.set(plateRead(f,0));a.set(plateRead(f,1),1024);
    exportFile('surface-depth-m-'+f+'.npy',npy(a,[2,32,32]),'application/octet-stream')
  };
  $('savepatch').onclick=()=>{
    let a=['time_s,frame,side,row_v,column_u,depth_m,estimated_cell_load_N'];
    for(let k=0;k<2;k++){
      const t=plateRead(f,k),q=fieldMetrics(t,S[f][k].n);
      t.forEach((v,j)=>a.push([seconds(f),f,pairs[k],Math.floor(j/32),j%32,v,v*q.gain].join(',')))
    }
    exportFile('imprint-'+f+'.csv',a.join('\n')+'\n')
  };
  $('frames').onclick=()=>exportFile('map-'+key+'-'+f+'.csv',frameCSV());
  $('series').onclick=()=>exportFile('load-'+key+'.csv',totalCSV());
  $('jsonsave').onclick=()=>exportFile('request.json',$('json').textContent+'\n','application/json');
  $('array').onclick=()=>{const {data,meta}=makePayload(requestCache);exportFile('touch-'+key+'-'+f+'.npy',npy(data,meta.shape),'application/octet-stream')};
  $('meta').onclick=()=>{const {meta}=makePayload(requestCache);exportFile('touch-'+key+'-'+f+'.json',JSON.stringify(meta,null,2)+'\n','application/json')};
  new ResizeObserver(()=>plot()).observe($('timeline'));
  initialize(()=>{staticWords();render()})
}
initTouch();
