'use strict';
(()=>{
 const pick=$('syncPick'),panel=$('syncPanel'),vid=$('syncVideo'),mark=$('syncMarks'),map=$('syncMap'),mask=$('syncOverlay');
 const seek=$('syncSeek'),pads=[$('syncLeft'),$('syncRight')],wait=$('syncLoading'),rate=$('syncRate');
 const title=Object.fromEntries(PANEL.tasks.map(r=>[r.code,r.label_ko]));
 Object.assign(title,{Heat:'온도가 높은 그릇 고르기',lab:'시료 측정과 버튼 누르기',20100:'핀 삽입 · 시연 A',20101:'핀 삽입 · 시연 B',20102:'핀 삽입 · 시연 C'});
 for(const [group,codes] of [['LIBERO',['O1','O2','G1','G2','G3','G4','S1','S2','L1','L2','K1','K2','T1','T2','T3']],['M3L의 삽입 환경',['20100','20101','20102']],['온도 실험',['Heat','lab']]]){
   const opt=document.createElement('optgroup');opt.label=group;
   for(const k of codes)opt.append(new Option((k.length===2?k+' · ':'')+title[k],k));
   pick.append(opt)
 }
 const reduce=matchMedia('(prefers-reduced-motion: reduce)');
 const update=(k,v)=>{$('sync'+k).textContent=v};
 const colors=['#1675ff','#f8791d','#8c43f1'];
 let file=null,samples=null,frame=0,tick=0,stride=5,dt=.01,prop='stock',touch='skill',axis='n',view='oblique',projection='sum',which=null,active=null;
 let tag=0,loaded=false,show=false,auto=true,seen=false,pending=0,requested=null,preload=false,started=false,patch=null,patchJob=0,viewOnLoad=null;
 const grid=new Float32Array(6144),options=new URLSearchParams(location.search),fmt=SkillForce.display;
 const patchList=new Set(['O1','O2','G3','G4','S2','L1','L2','K2','T1','T2','T3','lab']);
 const sides=['왼쪽','오른쪽'],profileTitle=['원본','보정'];
 const showPoint=$('syncHits'),vectors=$('syncVectors'),canvas=$('syncTimeline');
 SkillForce.legend($('syncScale'));
 if([...pick.options].some(q=>q.value===options.get('scene')))pick.value=options.get('scene');
 if(options.get('geometry')==='fitted')prop='fitted';
 if(['sum','many','position'].includes(options.get('overlay')))projection=options.get('overlay');
 pressed('#syncProjection',projection);
 function sound(){
   update('Sound',vid.muted?'소리 켜기':'소리 끄기');
   $('syncSound').setAttribute('aria-pressed',String(!vid.muted))
 }
 function legend(){
   if(!file)return;
   const m=file.profile==='m3l',k=pick.value,extra=['Heat','lab'].includes(k);
   const label=extra?'추가 과제':m?'M3L · 삽입':'LIBERO · 시연 0';
   update('Check',label+'  /  '+(file.terminal?'마지막에 목표 충족':'마지막에 목표 미충족'));
   update('Resolution',m?'외부 A는 원래 64×64, 보조 B와 손목·깊이는 128×128이다. 동작과 촉각 간격은 모두 22 ms다. 깊이 유효 범위는 70~500 mm다.':
    (extra?'외부 A는 위에서, B는 '+(k==='lab'?'오른쪽':'사선')+'에서 본다. 영상은 384×288, 깊이는 40~2,000 mm다.':'외부 A와 손목은 공개 시연의 시점을 유지했다. 보조 B는 왼쪽 위다. 영상은 128×128, 깊이는 70~2,000 mm다.')+' 영상은 50 ms마다, 패드는 10 ms마다 기록됐다. 영상은 해당 시각 또는 바로 앞 프레임이다. ±1과 시간 막대로 영상 사이의 촉각도 볼 수 있다.');
   update('ForceScale',m?'패드 크기는 22×37.5 mm다. 각 충돌 칸 중심에서 77점에 힘을 배분한다. 원래 각도 지도에서 한 칸이 차지하는 실제 길이는 접촉 거리에 따라 달라진다. 화면은 패드의 +x와 −z 방향을 각각 오른쪽과 위로 두었다.':
    '16×16 mm 패드의 접촉점마다 가까운 세 점에 힘을 분배한다. 32×32 충돌 격자에서는 패드 쪽 표면 좌표를 0.5 mm 간격으로 모은다. 모서리와 뒷면, 로봇끼리의 접촉도 포함한다. + 기호는 77점 배분에 사용한 충돌 중점이다.');
   const comment=m?'핀을 이미 잡은 상태로 시연이 시작된다. 길고 좁은 두 줄을 따라 힘이 실리는 이유는 집게가 핀의 좁은 부분을 쥐고 있기 때문이다. 삽입 성공은 별도 기준으로 판정한다.':
    k==='lab'?'시료 용기의 원통이 손끝을 누른다. 6.45초에 스킬북 77점, 충돌 격자, 접촉면 추정을 차례로 비교해 보자.':
    k==='Heat'?'모양이 같은 세 그릇 중 가장 따뜻한 그릇을 고른다. 촉각은 어느 손끝이 그릇에 닿았는지, 열화상은 어떤 그릇이 따뜻한지 보여 준다.':
    ['G1','K1','G2'].includes(k)?'손가락 몸체로 물체를 밀거나 걸어 움직였다. 이 시연에서는 물체가 손끝 패드에 닿은 시점이 없다. 보라색 화살표는 패드 밖에 작용한 힘을 표시한다.':
    k.startsWith('T')?'이 과제는 지시문이 그릇의 위치를 알려 준다. 열화상으로 가장 따뜻한 그릇을 찾는 조건은 별도로 추가했다.':
    k==='O1'?'캔 전체가 손끝에 닿지는 않는다. 원본 4.55초에 충돌점이 모인 쪽과 면이 넓게 겹치는 쪽을 비교해 보자.':
    k==='K2'?'책의 평평한 표면과 패드가 넓게 겹쳐도 물리 엔진은 모서리의 몇 점으로 힘을 계산할 수 있다.':
    '손이 물체를 가려도 패드에 힘이 걸린 순간과 힘이 풀린 순간을 구분할 수 있다.';
   update('Story',comment+(m?'':file.profile==='stock'?' 원본 충돌 형상을 유지했다.':' 보정판은 보이는 물체 표면에 맞춰 손과 충돌하는 형상을 바꿨다. 명령이 같아도 접촉 이후의 궤적과 종료 판정이 바뀔 수 있다.'));
   const link=$('syncDetail');
   link.href=m?'touch.html?clip='+k:k==='Heat'?'#heat':k==='lab'?'#assay':'tasks.html?case='+k;
   link.textContent=m?'삽입 촉각 자세히 보기 ↗':k==='Heat'?'온도 대조 보기 ↓':k==='lab'?'실험대 세팅 보기 ↓':'이 과제의 다른 시연 ↗';
   update('Jump',(file.focusKind==='hand'?'손이 닿은 순간':'접촉 순간')+' · '+(file.focusTick*dt).toFixed(2)+'초 ↘');
   update('Hz',m?'영상·촉각 22 ms':'영상 50 ms · 촉각 10 ms');
   $('syncPrev').title=$('syncNext').title='한 번에 '+Math.round(dt*1000)+' ms';
 }
 function overlays(){
  const c=mask.getContext('2d'),w=mask.width/2,h=mask.height/2;
  c.clearRect(0,0,w*2,h*2);mask.dataset.glyphs="0";
  if(!file||!mark.checked||tick%stride||vid.seeking||requested!==null)return;
  const e=file.events[frame],rows=file.arrows,arr=rows.segments;
  function ring(x,y,color,small){
   SkillForce.dot(c,x,y,small?6:11,'#0930498a','#09263cb3',10);
   SkillForce.dot(c,x,y,small?6:11,color,'#ffffff',5)
  }
  let shown=0;
  for(let v=0;v<3;v++){
   const X=v===1?w:0,Y=v===2?h:0;
   c.save();c.beginPath();c.rect(X,Y,w,h);c.clip();
   if(projection==='position'){
    for(const [kind,,...coords] of e[5]){
     const xy=coords[v];if(xy){ring(X+xy[0]*w,Y+xy[1]*h,colors[Math.min(kind,2)],kind>1);shown++}
    }
   }else{
    for(let s=rows.ofs[frame];s<rows.ofs[frame+1];s++){
     const base=s*15,k=arr[base],j=arr[base+1],a=base+3+v*4;
     const many=projection==='many'&&k<2;
     if(many!==(j>=0)||arr[a]===-9)continue;
     const x=X+arr[a]*w,y=Y+arr[a+1]*h,u=X+arr[a+2]*w,z=Y+arr[a+3]*h;
     const chosen=many&&touch==='skill'&&which?.side===k&&which.i===j;
     const col=chosen?'#fff593':colors[Math.min(k,2)];
     if(many)SkillForce.dot(c,x,y,3.3,col,'white',2.5);else ring(x,y,col,k>1);
     if(Math.hypot(u-x,z-y)>3){
      const du=u-x,dv=z-y,r=many?7:12;
      const cx=du>0?(X+w-r-x)/du:du<0?(X+r-x)/du:Infinity;
      const cy=dv>0?(Y+h-r-y)/dv:dv<0?(Y+r-y)/dv:Infinity;
      const shrink=Math.max(0,Math.min(1,cx,cy));
      SkillForce.arrow(c,x,y,x+du*shrink,y+dv*shrink,col,many&&!chosen?4.2:8,many?12:21,'#ffffffef');
      if(!many)SkillForce.dot(c,x,y,6,col);
     }
     shown++;
    }
   }
   if(which&&which.side>=0&&touch==='skill'){
    for(let s=rows.ofs[frame];s<rows.ofs[frame+1];s++){
     const b=s*15,a=b+3+v*4;
     if(arr[b]!==which.side||arr[b+1]!==which.i||arr[a]===-9)continue;
     const x=X+w*arr[a],y=Y+h*arr[a+1];
     SkillForce.dot(c,x,y,15,null,'#081821',8);SkillForce.dot(c,x,y,15,null,'#fff78e',5)
    }
   }else if(v===2&&which&&touch==='cells'){
    for(const [id,,xy] of e[6]||[])if(id===which.side*1024+which.i&&xy)ring(xy[0]*w,(xy[1]+1)*h,'#fff050',true)
   }
   c.restore()
  }
  mask.dataset.glyphs=String(shown)
 }
 function makeTimeline(){
  const g=canvas.getContext('2d'),w=canvas.width,h=canvas.height;
  g.clearRect(0,0,w,h);
  for(let i=0;i<4;i++){
   g.fillStyle='#edf2fa';g.fillRect(0,i*23,w,17);
   g.fillStyle=[...colors,'#8a98a9'][i];
   for(let t=0;t<samples.n;t++){
    const b=samples.events[t];
    if(i<2?b[i].length:i===2?b[2].length||b[3].length:b[4])g.fillRect(t*w/samples.n,i*23,Math.max(1,w/samples.n+.2),17)
   }
  }
 }
 function contacts(){
  const e=samples.events[tick],p=!!(e[0].length||e[1].length),hand=!!(e[2].length||e[3].length);
  const when=tick*dt,whenCam=frame*file.dt;
  const times='영상 '+whenCam.toFixed(3)+' s · 촉각 '+when.toFixed(3)+' s';
  update('Timing',times+(tick%stride?'  /  '+Math.round((when-whenCam)*1000)+' ms 차이로 화살표를 숨김':'  /  같은 시각'));
  $('syncTiming').classList.toggle('delayed',!!(tick%stride));
  let explanation=SkillTracks.detail(samples,tick,touch==='cells');
  if(!p&&hand&&!e[4])explanation='패드 접촉 없음 · '+explanation;
  if(!p&&!hand&&!e[4]){
   const next=samples.events.findIndex((r,j)=>j>tick&&(r[0].length||r[1].length||r[2].length||r[3].length));
   explanation=next>=0?'현재 외부 접촉 없음 · '+((next-tick)*dt).toFixed(2)+'초 뒤 손이 닿음':'외부 접촉이 끝난 시점';
  }
  update('Track',explanation);
  const regions=['왼쪽 손가락 몸체','오른쪽 손가락 몸체','손바닥'];
  const other=regions.map((s,j)=>[s,samples.outside?.[tick*3+j]]).filter(([,f])=>f>0);
  update('Outside',other.length?'패드 합력에서 제외   '+other.map(([name,z])=>name+' '+fmt(z)+' N').join('  ·  '):'');
 }
 function contactDots(s){
  if(!showPoint.checked||!file.hits||!['skill','cells'].includes(touch))return [];
  const h=file.hits,v=h.points,dots=[];
  for(let j=h.ofs[tick];j<h.ofs[tick+1];j++){
   const i=j*15;if(v[i]!==s)continue;
   const yes=which?.side===s&&(touch==='skill'?[v[i+4],v[i+5],v[i+6]].includes(which.i):v[i+3]===which.i);
   dots.push([v[i+1],v[i+2],yes])
  }
  return dots
 }
 function signals(){
  const pin=file.profile==='m3l';
  const status=touch==='patch'?(patch?patch.covered[tick]:[3,3]):[0,0];
  const xyz=touch==='skill'?file.read77(tick):touch==='patch'?(patch?patch.cells.read(tick,grid):grid.fill(0)):touch==='native'?file.native.read(frame,grid):samples.cells.read(tick,grid);
  return {pin,xyz,status}
 }
 function selectedLabel(p,kind){
   const k=p.i;
   if(kind==='skill')return sides[p.side]+' '+(k+1)+'번';
   const row=Math.floor(k/32);
   return sides[p.side]+' ('+(k%32+1)+', '+(kind==='cells'&&file.profile==='m3l'?32-row:row+1)+')'
 }
 function drawPads(){
  if(!file)return;
  const {pin,xyz,status}=signals(),is77=touch==='skill',base=axis==='n';
  const stats=[0,1].map(j=>SkillForce.stats(xyz,j));
  const j=stats[1].peak>stats[0].peak?1:0;
  active=which??(stats[j].peak>0?{side:j,i:stats[j].top}:null);
  if(active&&status[active.side])active=null;
  stats.forEach((a,j)=>{
    update('Force'+j,status[j]?'추정 제외':(base?'ΣFz  ':'|ΣT|  ')+fmt(base?a.z:a.shear)+' N');
    update('Vector'+j,status[j]?'—':'x '+fmt(a.x)+'   y '+fmt(a.y)+'   z '+fmt(a.z));
    SkillForce.draw(pads[j],xyz,j,{sites:file.sites,kind:touch,axis,oblique:view==='oblique',vectors:vectors.checked,selected:active?.side===j?active.i:-1,pin,hits:contactDots(j),status:status[j]});
    pads[j].setAttribute('aria-label',sides[j]+' 패드. '+(status[j]?'추정 불가':a.count+'곳 활성. 합력 '+[a.x,a.y,a.z].map((z,i)=>'F'+'xyz'[i]+' '+fmt(z)+' 뉴턴').join(', '))+'. 방향키로 선택');
  });
  $('syncMinus').hidden=!base;
  update('ScaleTitle',(is77?'점':'칸')+' 한 곳의 '+(base?'Fz':'전단력 크기')+' (N)');
  if(active){
   const j=3*(active.side*(xyz.length/6)+active.i);
   update('Point',(which?'선택 ':'최대 ')+selectedLabel(active,touch));
   update('Values',['Fx','Fy','Fz'].map((k,i)=>k+' '+fmt(xyz[j+i],3)).join('  ·  ')+' N')
  }else{
   update('Point',status.some(Boolean)?'접촉면 미표시':'활성점 없음');
   update('Values',status.includes(3)?'기록을 불러오는 중':status.includes(2)?'로봇 내부 접촉':status.includes(1)?'안쪽 면의 겹침을 확인할 수 없음':samples.events[tick][2].length||samples.events[tick][3].length?'손의 다른 부위가 닿음':'힘이 걸린 시점으로 이동하세요')
  }
  $('syncAuto').disabled=!which;
  $('syncProof').hidden=!is77||!active;
  const high=Math.max(...stats.map(s=>s.peak));
  $('syncRange').hidden=high<100;
  if(high>=100)update('Range','한 '+(is77?'점':'칸')+'의 힘 크기가 '+fmt(high)+' N까지 올라간 시점이다. 시뮬레이터의 큰 접촉값을 그대로 표시한다.');
  $('syncShowHits').hidden=pin||touch==='patch';
  const e=samples.events[tick];
  const str=touch==='patch'?'형상과 패드의 겹침 깊이로 힘을 배분한 추정치다. '+(status.some(Boolean)?'겹침을 확인할 수 없거나 자체 접촉이 섞인 패드는 제외한다.':'직접 측정한 압력이나 정책 입력이 아니다.'):
   touch==='native'?'M3L의 원본 각도 구획이다. 각 칸의 물리적 넓이는 일정하지 않다.':
   is77?(pin?'M3L의 충돌 칸 중심에서 가까운 세 점으로 나눈 값이다. ':'각 접촉점에서 가까운 세 점으로 힘을 나눈다. ')+(view==='front'?'정면 화살표는 Fx·Fy만 표시한다.':'입체 화살표는 Fx·Fy·Fz를 함께 표시한다.'):
   pin?'가로 22 mm, 세로 37.5 mm의 충돌 격자별 합력이다.':'패드 표면에서 0.5 mm 단위로 모았다. 접촉점이 한 칸에 몰릴 수 있다.';
  const zero=!e[0].length&&!e[1].length;
  let why='';
  if(zero&&(e[2].length||e[3].length)&&!e[4])why='손끝 패드에 힘이 걸리지 않았다. 손가락 몸체와 손바닥의 힘은 아래에 따로 표시한다.';
  else if(zero&&e[4])why='패드가 로봇의 다른 부분과 닿았다. 물체를 잡은 힘으로 볼 수 없다.';
  else if(zero&&file.focusKind!=='hand')why='이 시점에는 패드 접촉이 없다. ‘접촉 순간’을 누르면 힘이 걸린 때로 이동한다.';
  update('Mode',why||str);
  $('syncDownload').disabled=status.includes(3);
  overlays()
 }
 function waveform(i){
   const c=$('syncWave').getContext('2d'),w=c.canvas.width,h=c.canvas.height;
   c.fillStyle='#f0f5fc';c.fillRect(0,0,w,h);
   c.lineWidth=1.5;c.strokeStyle='#bacde3';c.beginPath();c.moveTo(0,h/2);c.lineTo(w,h/2);
   for(let j=1;j<5;j++){c.moveTo(w*j/5,0);c.lineTo(w*j/5,h)}c.stroke();
   const last=Math.min(file.audio.length/2,Math.round(i*dt*1000));
   const shape=x=>Math.asinh(x/32)/Math.asinh(32768/32);
   let level=0;
   c.lineWidth=2;c.strokeStyle='#1658dc';c.beginPath();
   for(let j=Math.max(0,last-250);j<last;j++){
    let x=(250+j-last+.5)*w/250;
    const a=file.audio[j*2],b=file.audio[j*2+1];
    level=Math.max(level,Math.abs(a),Math.abs(b));
    const lo=h*(1-shape(a))/2,hi=h*(1-shape(b))/2;
    c.moveTo(x,lo);c.lineTo(x,hi)
   }c.stroke();
   $('syncWaveStat').textContent=last?(level?Math.round(20*Math.log10(level/32768))+' dBFS':'무음'):'';
 }
 function perm(){
  if(!file)return;
  const q=new URLSearchParams({scene:pick.value,tick:String(tick),touch,overlay:projection});
  if(file.profile==='fitted')q.set('geometry','fitted');
  if(view==='front')q.set('view','front');
  if(axis==='shear')q.set('axis','shear');
  if(which&&touch==='skill')q.set('point',(which.side?'R':'L')+(which.i+1));
  $('syncPermalink').href='?'+q.toString()+'#streams'
 }
 function paint(t,fresh=false){
  if(!file)return;
  t=fit(Math.round(t),0,samples.n-1);
  if(t===tick&&!fresh)return;
  tick=t;frame=Math.floor(tick/stride);
  seek.value=t;seek.setAttribute('aria-valuetext',(t*dt).toFixed(3)+'초, '+t+'번 촉각 시점');
  update('Clock',(tick*dt).toFixed(3)+' s  ·  #'+tick);
  update('Depth','유효 '+Math.round(100*file.goodD[frame]/file.width/file.height)+'%');
  const h=file.heat.subarray(frame*768,(frame+1)*768);thermal($('syncHeat'),h);update('Temp',(Math.max(...h)/10).toFixed(1)+' °C');
  update('Ages','열화상은 32×24칸의 겉보기 온도다. 숫자는 화면 전체의 최댓값이다. 두 부분 화면의 취득 시각은 '+file.pages[frame].map(t=>(t/1000).toFixed(3)+'초').join('와 ')+'다. 소리는 현재 촉각 시각까지의 합성 신호다.');
  $('syncCursor').style.left=100*tick/(samples.n-1)+'%';
  contacts();drawPads();waveform(t);perm();
  $('syncPrev').disabled=!tick;$('syncNext').disabled=tick===samples.n-1;
  panel.dataset.tick=String(tick);panel.dataset.frame=String(frame);
 }
 function chooseTouch(next){
  if(!file)return;
  if(next==='patch'&&(!patchList.has(file.code)||file.profile!=='stock')||next==='native'&&!file.native)next='skill';
  if(!['skill','cells','patch','native'].includes(next))next='skill';
  which=null;touch=next;pressed('#syncSensor',next);
  if(touch==='patch'&&!patch){
   const old=tag,job=++patchJob;
   SkillTracks.load('patch_'+file.code).then(data=>{
    if(old!==tag||job!==patchJob)return;
    if(data.n!==samples.n)throw Error('접촉면 시간축이 다릅니다.');
    patch=data;drawPads()
   }).catch(e=>{
    if(tag===old&&job===patchJob&&touch==='patch'){chooseTouch('skill');update('Mode','접촉면 기록을 읽지 못해 77점으로 돌아왔다. 다시 선택하면 재시도한다.');console.error(e)}
   });
  }
  contacts();drawPads();perm()
 }
 function status(){
  const title=!vid.paused?'멈추기':vid.ended||loaded&&tick===samples.n-1?'다시':'재생';
  update('Play',title);update('Quick',title)
 }
 function pause(){vid.pause();cancel();status()}
 function manual(){auto=false;pause()}
 function step(t,playAfter=false,explicit=true){
   if(!file||!loaded)return;
   if(explicit)auto=false;
   t=fit(Math.round(t),0,samples.n-1);
   requested={t,playAfter};pause();
   const frameStart=Math.floor(t/stride)*file.dt;
   const target=frameStart+Math.max(.001,Math.min(file.dt*.09,.0035));
   if(Math.abs(vid.currentTime-target)<.0001&&!vid.seeking){sought();return}
   vid.currentTime=target;
   mask.getContext('2d').clearRect(0,0,mask.width,mask.height)
 }
 function sought(){
  if(!file||!loaded||vid.seeking)return;
  const k=fit(Math.floor(vid.currentTime/file.dt+1e-5),0,file.n-1);
  const q=requested;requested=null;
  if(q&&Math.floor(q.t/stride)!==k){
    paint(k*stride,true);update('Timing','이 시점의 영상을 읽지 못해 실제 영상 시각으로 맞췄다.');status();return
  }
  paint(q?q.t:k*stride,true);status();
  if(q?.playAfter&&(!auto||show&&!document.hidden))play();else watch()
 }
 function play(){
   if(!loaded)return;
   if(requested){requested.playAfter=true;return}
   if(vid.ended||tick===samples.n-1){step(0,true,false);return}
   vid.play().catch(status)
 }
 function watch(){
  if(vid.paused||pending||!loaded)return;
  if(vid.requestVideoFrameCallback){
    pending=vid.requestVideoFrameCallback((_,meta)=>{pending=0;if(!vid.seeking&&file&&!requested)paint(Math.round(meta.mediaTime/file.dt)*stride);watch()});
  }else pending=requestAnimationFrame(()=>{pending=0;if(!vid.seeking&&file&&!requested)paint(Math.floor(vid.currentTime/file.dt+1e-5)*stride);watch()})
 }
 function cancel(){
  if(!pending)return;
  if(vid.cancelVideoFrameCallback)vid.cancelVideoFrameCallback(pending);else cancelAnimationFrame(pending);
  pending=0
 }
 function resume(){
   if(!auto||!loaded||!show||document.hidden||reduce.matches||!vid.muted||$('reelsToggle')?.getAttribute('aria-pressed')!=='true')return;
   if(!seen||!vid.ended){seen=true;play()}
 }
 function change(code,reason='initial'){
  const m=code.startsWith('20'),whichProfile=m?'m3l':prop,my=++tag;
  const id=whichProfile+'_'+code,isInitial=reason==='initial';
  preload=true;cancel();vid.pause();vid.muted=true;sound();file=null;samples=null;patch=null;patchJob++;loaded=false;seen=false;
  const startTick=isInitial&&options.has('tick')?Number(options.get('tick')):null;
  auto=isInitial&&!reduce.matches&&!options.has('contact')&&startTick===null;
  let next=isInitial?options.get('touch')||'skill':reason==='switch'?touch:'skill';
  if(isInitial&&options.get('view')==='front')view='front';
  if(isInitial&&options.get('axis')==='shear')axis='shear';
  pressed('#syncAxis',axis);pressed('#syncView',view);
  requested=null;which=null;tick=frame=0;
  $('syncProfile').hidden=m;pressed('#syncProfile',prop);
  $('syncSensor').querySelector('[data-id=native]').hidden=!m;
  const patchBtn=$('syncSensor').querySelector('[data-id=patch]');
  patchBtn.hidden=m;
  patchBtn.disabled=!patchList.has(code)||prop==='fitted';
  patchBtn.title=patchBtn.disabled?'이 기록에서 패드 안쪽 면의 겹침을 검증할 수 없다.':'겹침 깊이에 비례해 배분한 힘';
  $$('#syncShort button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.code===code&&whichProfile!=='fitted')));
  panel.setAttribute('aria-busy','true');wait.hidden=false;wait.textContent='같은 시점의 기록을 불러오는 중';wait.onclick=null;
  mask.getContext('2d').clearRect(0,0,mask.width,mask.height);
  const aspect=['lab','Heat'].includes(code)?4/3:1;
  map.style.aspectRatio=String(aspect);panel.classList.toggle('wide',aspect>1);
  mask.height=Math.round(mask.width/aspect);
  const videoReady=new Promise((resolve,reject)=>{
   vid.preload='auto';setVideo(vid,'media/sync/'+id+'.mp4?v=53',resolve,()=>reject(Error('시연 영상을 불러오지 못했습니다.')))
  });
  Promise.all([SkillTracks.load(id),videoReady]).then(([x])=>{
   if(my!==tag)return;
   if(!x.read77||!x.arrows||Math.abs(vid.duration-x.n*x.dt)>.006)throw Error('영상과 촉각 기록을 확인해 주세요.');
   file=x;samples=x.samples||x;stride=m?1:5;dt=x.dt/stride;
   if(samples.n!==(file.n-1)*stride+1)throw Error('센서 시간 길이가 다릅니다.');
   loaded=true;seek.max=samples.n-1;vid.playbackRate=+rate.value;
   panel.dataset.scene=id;
   const target=Number.isFinite(startTick)?fit(startTick,0,samples.n-1):auto?Math.max(0,Math.floor((x.focusTick-.9/dt)/stride)*stride):x.focusTick;
   legend();makeTimeline();chooseTouch(next);
   const chosen=isInitial&&touch==='skill'&&/^([LR])([1-9]|[1-6]\d|7[0-7])$/.exec(options.get('point')||'');
   if(chosen)which={side:chosen[1]==='L'?0:1,i:+chosen[2]-1};
   paint(target,true);
   step(target,false,false);status();resume()
  }).catch(e=>{if(my!==tag)return;wait.hidden=false;wait.textContent=e.message+' 눌러서 다시 시도';wait.onclick=()=>change(code,reason);console.error(e)})
 }
 function visible(){
   if(!loaded||requested||vid.seeking||vid.readyState<2)return;
   wait.hidden=true;panel.setAttribute('aria-busy','false')
 }
 vid.onplay=()=>{status();watch()};vid.onplaying=()=>{visible();watch()};
 vid.onpause=()=>{cancel();status()};
 vid.onended=()=>{if(!file)return;if(auto){auto=false;step(file.focusTick)}else paint(samples.n-1,true);status()};
 vid.onseeked=()=>{sought();visible()};
 vid.onloadeddata=visible;
 seek.oninput=()=>step(+seek.value);
 rate.onchange=()=>vid.playbackRate=+rate.value;
 $('syncPrev').onclick=()=>step((requested?.t??tick)-1);$('syncNext').onclick=()=>step((requested?.t??tick)+1);
 $('syncQuick').onclick=$('syncPlay').onclick=()=>{auto=false;if(vid.paused)play();else pause()};
 $('syncStart').onclick=()=>step(0,true);
 $('syncSound').onclick=()=>{auto=false;vid.muted=!vid.muted;sound();if(!vid.muted&&vid.paused)play()};
 $('syncJump').onclick=()=>{if(file){which=null;step(file.focusTick)}};
 $('syncAuto').onclick=()=>{which=null;drawPads();perm()};
 mark.onchange=()=>{if(file)overlays()};
 showPoint.onchange=vectors.onchange=drawPads;
 canvas.onclick=e=>{const b=canvas.getBoundingClientRect();if(samples)step((e.clientX-b.left)/b.width*(samples.n-1))};
 $('syncRig').onclick=()=>{const s=$('tourSelect');if(s&&s.value!==pick.value){s.value=pick.value;s.dispatchEvent(new Event('change'))}};
 pick.onchange=()=>change(pick.value,'scene');
 $$('#syncShort button').forEach(b=>b.onclick=()=>{prop='stock';pick.value=b.dataset.code;change(pick.value,'scene')});
 bind('#syncProfile',v=>{if(v!==prop){prop=v;change(pick.value,'switch')}});
 bind('#syncSensor',v=>{manual();chooseTouch(v)});
 bind('#syncAxis',v=>{axis=v;drawPads();perm()});
 bind('#syncView',v=>{view=v;drawPads();perm()});
 bind('#syncProjection',v=>{projection=v;mark.checked=true;overlays();perm()});
 pads.forEach((cv,j)=>{
   cv.onclick=e=>{
    if(!file)return;
    manual();const i=SkillForce.at(cv,e);
    which=i<0||which?.side===j&&which.i===i?null:{side:j,i};drawPads();perm()
   };
   cv.onkeydown=e=>{
    if(!file||!['ArrowUp','ArrowDown','ArrowRight','ArrowLeft','Escape'].includes(e.key))return;
    e.preventDefault();manual();
    which=e.key==='Escape'?null:{side:j,i:SkillForce.move(cv,active?.side===j?active.i:SkillForce.stats(signals().xyz,j).top,e.key)};drawPads();perm()
   }
 });
 $('syncDownload').onclick=()=>{
  if(!file)return;manual();
  const {xyz,status,pin}=signals(),n=xyz.length/6,sz=pin?[22,37.5]:[16,16];
  const text=['scene,tick,time_s,video_frame,representation,side,point_1based,x_mm,y_mm,Fx_N,Fy_N,Fz_N,coverage'];
  for(let s=0;s<2;s++)for(let i=0;i<n;i++){
    const j=3*(s*n+i),uv=n===77?file.sites[i]:[(i%32+.5)/16-1,(Math.floor(i/32)+.5)/16-1];
    const xy=touch==='native'?['','']:[uv[0]*sz[0]/2,uv[1]*sz[1]/2*(pin&&touch==='cells'?-1:1)];
    text.push([panel.dataset.scene,tick,(tick*dt).toFixed(3),frame,touch==='skill'?'skillbook77':touch,s?'R':'L',i+1,...xy,...(status[s]?['','','']:xyz.subarray(j,j+3)),['available','no_face_support','self_contact','loading'][status[s]]].join(','))
  }
  exportFile(panel.dataset.scene+'-'+touch+'-'+tick+'.csv',text.join('\n')+'\n')
 };
 // Explain a single sensor reading from unmodified source rows, on demand.
 let boxMap=null;
 function insertionMap(){
   if(boxMap)return boxMap;
   boxMap=Array.from({length:1024},(_,index)=>{
     const u=((index%32+.5)/32-.5)*22,v=(.5-((index>>5)+.5)/32)*37.5;
     const near=file.sites.map(([x,y],j)=>({j,r2:(x*11-u)**2+(y*18.75-v)**2}))
       .sort((a,b)=>a.r2-b.r2||a.j-b.j).slice(0,3);
     const w=near.map(x=>1/(x.r2+.65**2)),sum=w[0]+w[1]+w[2];
     return {u,v,near:near.map(a=>a.j),weight:w.map(x=>x/sum)}
   });
   return boxMap
 }
 function sourceRows(a){
   const rows=[];
   if(file.hits){
    const h=file.hits,v=h.points;
    for(let j=h.ofs[tick];j<h.ofs[tick+1];j++){
     const i=15*j;if(v[i]!==a.side)continue;
     const near=Array.from(v.subarray(i+4,i+7)),pos=near.indexOf(a.i);
     if(pos<0)continue;
     rows.push({u:v[i+1]*8,v:v[i+2]*8,near,weight:Array.from(v.subarray(i+7,i+10)),pos,
                name:v[i+14]?'로봇 내부':SkillTracks.name(file,v[i+13]),xyz:Array.from(v.subarray(i+10,i+13))})
    }
   }else{
    const source=samples.cells,locations=insertionMap();
    for(let j=source.ofs[tick];j<source.ofs[tick+1];j++){
     const index=source.idx[j]-a.side*1024;
     if(index<0||index>=1024)continue;
     const row=locations[index],pos=row.near.indexOf(a.i);
     if(pos<0)continue;
     rows.push({...row,pos,name:'충돌 칸 '+(index%32+1)+', '+(32-(index>>5)),xyz:Array.from(source.f.subarray(j*3,j*3+3))})
    }
   }
   return rows
 }
 function showProof(){
  if(!file||!active||touch!=='skill')return;
  manual();
  const pin=file.profile==='m3l',proof=$('calcDialog'),rows=sourceRows(active);
  const v=file.read77(tick),i=(active.side*77+active.i)*3;
  const f=[...v.slice(i,i+3)],site=file.sites[active.i];
  const units=(u,w)=>'x '+fmt(u,2)+' mm, y '+fmt(w,2)+' mm';
  $('calcTag').textContent=pick.options[pick.selectedIndex].textContent+'  /  '+(tick*dt).toFixed(3)+'초';
  $('calcTitle').textContent=selectedLabel(active,'skill')+'에 걸린 힘';
  $('calcMeta').textContent='패드 중심을 기준으로 '+units(site[0]*(pin?11:8),site[1]*(pin?18.75:8));
  $('calcResult').replaceChildren(...f.map((x,k)=>{
   const item=document.createElement('div'),label=document.createElement('small'),strong=document.createElement('strong');
   label.textContent=['Fx · 전단','Fy · 전단','Fz · 압축'][k];strong.textContent=fmt(x,4)+' N';item.append(label,strong);return item
  }));
  const list=$('calcList');list.replaceChildren();
  const sum=[0,0,0];
  rows.sort((a,b)=>Math.hypot(...b.xyz)*b.weight[b.pos]-Math.hypot(...a.xyz)*a.weight[a.pos]);
  const extra=document.createElement('details'),summary=document.createElement('summary');
  summary.textContent='나머지 '+Math.max(0,rows.length-3)+'개 더 보기';extra.append(summary);
  for(const [id,row] of rows.entries()){
   const block=document.createElement('div'),name=document.createElement('b'),where=document.createElement('small'),weights=document.createElement('p');
   name.textContent=(id+1)+'. '+row.name;
   where.textContent=units(row.u,row.v);block.append(name,where);
   for(let j=0;j<3;j++){
    const item=document.createElement(j===row.pos?'strong':'span');
    item.textContent=(row.near[j]+1)+'번 '+(100*row.weight[j]).toFixed(2)+'%';weights.append(item)
   }
   block.append(weights);
   const mult=row.weight[row.pos];
   for(let j=0;j<3;j++){
    const entry=document.createElement('div');entry.className='calcAxis';
    const result=row.xyz[j]*mult;sum[j]+=result;
    for(const x of ['F'+'xyz'[j],fmt(row.xyz[j],4), '× '+mult.toFixed(4),'= '+fmt(result,4)+' N']){
     const q=document.createElement('span');q.textContent=x;entry.append(q)
    }
    block.append(entry)
   }
   (id>=3?extra:list).append(block)
  }
  if(rows.length>3)list.append(extra);
  const delta=Math.max(...sum.map((z,j)=>Math.abs(z-f[j])));
  proof.dataset.delta=String(delta);proof.dataset.sources=String(rows.length);
  $('calcReason').textContent=rows.length?'이 점에 힘을 보낸 '+(pin?'충돌 칸 ':'접촉점 ')+rows.length+'개의 기여량을 축별로 더했다. 각 위치에서 가장 가까운 세 점에 거리에 따라 나눈다.':'이 시점에 이 점으로 배분된 힘은 없다. 다른 측정점을 선택하거나 최대점을 눌러 보자.';
  $('calcNote').textContent='이 점에 기여한 힘이 큰 순서로 표시했다. 표의 반올림으로 마지막 자리는 달라질 수 있다.';
  $('calcJump').href='tactile-method.html#s3';
  proof.showModal();proof.scrollTop=0
 }
 $('syncProof').onclick=showProof;
 $('calcClose').onclick=()=>$('calcDialog').close();
 $('calcDialog').onclick=e=>{if(e.target===e.currentTarget)e.currentTarget.close()};


 const nearby=new IntersectionObserver(rows=>{if(rows.some(r=>r.isIntersecting)&&!preload)change(pick.value)},{rootMargin:'550px 0px'});
 nearby.observe(panel);
 const io=new IntersectionObserver(([r])=>{
  show=r.isIntersecting&&r.intersectionRatio>=.18;
  if(show){if(!preload)change(pick.value);resume()}else if(auto||!r.isIntersecting)pause();
 },{threshold:[0,.18]});io.observe(panel);
 document.addEventListener('visibilitychange',()=>document.hidden?pause():resume());
 $('reelsToggle').addEventListener('click',()=>{if(auto&&$('reelsToggle').getAttribute('aria-pressed')!=='true')pause();else resume()});
 if(location.hash==='#streams')change(pick.value)
})();
