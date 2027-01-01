'use strict';
(()=>{
 const $=id=>document.getElementById(id);
 const catalog=window.SkillbookCatalog;
 const reason={
  S1:'탁자에 드러난 그릇을 집습니다. 서랍에 가린 S2와 시야를 비교할 기준입니다.',
  S2:'같은 종류의 그릇을 서랍에서 꺼냅니다. 가리는 물체와 손의 접근 경로가 함께 바뀝니다.',
  O1:'원통을 쥐고 들어 올릴 때 양쪽 손끝의 접촉 위치가 어떻게 바뀌는지 볼 수 있습니다.',
  O2:'캔과 목적지는 같지만 상자의 모양과 질량이 다릅니다. 물체별로 달라지는 접촉을 살펴봅니다.',
  G1:'손가락 옆면으로 손잡이를 당기는 동안 안쪽 패드에 힘이 잡히지 않을 수 있습니다.',
  G2:'접시를 밀 때는 양쪽 패드로 잡을 필요가 없습니다. 손은 닿았지만 패드가 조용한 경우를 봅니다.',
  G3:'손잡이를 건드리는 짧은 순간을 찾아 영상과 손끝 힘을 비교할 수 있습니다.',
  G4:'좁은 랙에 다가가며 달라지는 손목 시야와 병까지의 거리를 함께 봅니다.',
  K1:'문을 열면 손잡이가 원을 따라 움직입니다. 직선으로 여는 G1과 힘의 방향을 비교합니다.',
  K2:'납작한 책을 좁은 칸에 맞출 때 집게에 가리는 부분과 옆면 접촉을 살펴봅니다.',
  L1:'스위치를 돌린 뒤 모카포트를 듭니다. 한 지시 안에서 조작 방식이 바뀝니다.',
  L2:'그릇을 집고 내려놓은 뒤 서랍을 닫습니다. 손에 닿는 대상이 단계마다 달라집니다.',
  T1:'앞쪽 그릇을 지시합니다. 온도 대조 과제도 이 장면의 시작 배치를 사용합니다.',
  T2:'가운데 그릇을 지시합니다. 양옆에 비슷한 물체가 있어도 위치로 목표를 구분합니다.',
  T3:'뒤쪽 그릇을 지시합니다. 같은 모양의 물체가 세 개여도 목표는 지시문으로 정해집니다.'
 };
 const titles={libero_10:'LIBERO-10',libero_spatial:'Spatial',libero_object:'Object',libero_goal:'Goal',libero_90:'LIBERO-90'};
 const filters={all:()=>true,selected:t=>!!t.code,core:t=>t.role==='core',control:t=>t.role==='position_control'};
 const order=Object.keys(reason);
 const ord=t=>t.code?order.indexOf(t.code):100+t.id;
 const rows=catalog.slice().sort((a,b)=>ord(a)-ord(b));
 const make=(type,cls,txt)=>{
  const el=document.createElement(type);el.className=cls;
  if(txt!==undefined)el.textContent=txt;
  return el;
 };
 const key=t=>t.code||'#'+String(t.id).padStart(3,'0');
 const clean=s=>s.normalize('NFC').toLowerCase().replace(/[\s·_,.-]+/g,'');
 const lookup=t=>clean([t.suite,t.task,t.title,t.code,...t.clips.map(row=>row[0])].join(' '));
 const keys=new Map(rows.map(t=>[t.id,lookup(t)]));
 const boxes=[...$('scopes').children];
 const detail=$('detail'),term=$('term'),suite=$('suite');
 const pageSize=15;
 let scope='all',page=1,current=null;
 function reflect(){
  const u=new URL(location.href);
  const params={scope:scope==='all'?'':scope,suite:suite.value==='all'?'':suite.value,q:term.value.trim(),page:page===1?'':String(page),id:current===null?'':String(current)};
  for(const [name,value] of Object.entries(params))if(value)u.searchParams.set(name,value);else u.searchParams.delete(name);
  try{history.replaceState(null,'',u.href)}catch{} // file viewers may deny query updates.
 }
 const link=(href,caption)=>{const a=make('a','blueLink',caption+' ↗');a.href=href;return a};
 function show(t){
  $('taskTag').textContent=t.suite+'　·　키트 번호 '+t.id+(t.code?'　·　'+t.code:'');
  $('taskImage').src=t.thumb;$('taskImage').alt=t.title+' 시작 장면';
  $('taskName').textContent=t.title;
  $('taskReason').textContent=reason[t.code]||'이 과제에서도 같은 일곱 입력을 요청할 수 있습니다.';
  $('taskKey').textContent=t.task;
  $('demoNumbers').textContent=t.demos.map(d=>String(d).padStart(2,'0')).join('　');
  $('taskCommand').textContent='bash benchmark.sh info '+(t.code||t.id);
  const links=$('taskLinks');links.replaceChildren();
  for(const [name,demo] of t.clips){
   links.append(link('index.html?scene='+name+'&geometry=compliant&contact=1#streams','시연 '+String(demo).padStart(2,'0')+' 보기'));
  }
  if(t.code){
   links.append(link('index.html?scene='+t.code+'&rig=scene#tour','3D 센서 배치'));
   links.append(link('index.html?scene='+t.code+'&geometry=stock&contact=1#streams','원본 물리 시연'));
  }
  if(!t.clips.length)links.append(make('p','hint','이 과제의 시연은 실행 키트에서 확인할 수 있습니다.'));
  if(t.role==='position_control')links.append(link('index.html#bowls','온도 대조'));
  current=t.id;reflect();detail.showModal();detail.scrollTop=0;
 }
 function reset(){
  scope='all';term.value='';suite.value='all';page=1;render();term.focus({preventScroll:true});
 }
 function pageButton(i,title,disabled){
  const b=make('button','',title);
  b.type='button';b.disabled=disabled;
  if(i===page)b.setAttribute('aria-current','page');
  b.addEventListener('click',()=>{
   page=i;render();
   $('filter').scrollIntoView({behavior:'instant'});
   $('taskList').firstElementChild?.focus({preventScroll:true});
  });
  return b;
 }
 function card(t){
  const b=make('button','taskEntry'),img=make('img',''),body=make('span','cardCopy');
  b.type='button';b.dataset.id=t.id;b.setAttribute('aria-haspopup','dialog');
  img.src=t.thumb;img.alt='';img.width=128;img.height=128;
  const meta=make('span','meta');
  meta.append(make('span','key',key(t)),make('span','',titles[t.suite]));
  if(t.clips.length)meta.append(make('span','clipTag','시연 ↗'));
  if(t.code)b.classList.add('curated');
  const title=make('strong','',t.title.replace(/^(주방|서재|거실)\s*\d+\s*·\s*/,''));
  body.append(meta,title);
  if(reason[t.code])body.append(make('span','why',reason[t.code]));
  b.append(img,body);b.onclick=()=>show(t);
  return b;
 }
 function render(){
  const q=clean(term.value.trim()),idOnly=/^#?\d+$/.test(q);
  const results=rows.filter(t=>filters[scope](t)&&(suite.value==='all'||t.suite===suite.value)&&
    (!q||(idOnly?Number(q.replace('#',''))===t.id:keys.get(t.id).includes(q))));
  const totalPages=Math.max(1,Math.ceil(results.length/pageSize));
  page=Math.min(totalPages,Math.max(1,page));
  for(const b of boxes)b.setAttribute('aria-pressed',String(b.dataset.scope===scope));
  const first=(page-1)*pageSize,items=results.slice(first,first+pageSize);
  $('resultCount').textContent=(totalPages>1?results.length+'개 중 '+(first+1)+'–'+(first+items.length)+'번째':results.length+'개 과제')+
    (items.length?'　·　과제를 눌러 시연과 원본 이름을 확인하세요.':'');
  $('comparison').hidden=scope!=='control'||!results.length;
  $('none').hidden=!!results.length;
  $('taskList').replaceChildren(...items.map(card));
  const pager=$('pager');pager.replaceChildren();pager.hidden=totalPages<=1;
  if(totalPages>1){
   pager.append(pageButton(page-1,'이전',page===1));
   const left=Math.max(1,Math.min(page-2,totalPages-4));
   for(let i=left;i<=Math.min(left+4,totalPages);i++)pager.append(pageButton(i,String(i),false));
   pager.append(pageButton(page+1,'다음',page===totalPages));
  }
  reflect();
 }
 $('close').onclick=()=>detail.close();
 detail.addEventListener('click',e=>{
  if(e.target!==detail)return;
  const r=detail.getBoundingClientRect();
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)detail.close();
 });
 detail.addEventListener('close',()=>{current=null;reflect()});
 for(const b of boxes)b.onclick=()=>{scope=b.dataset.scope;page=1;render()};
 term.oninput=suite.onchange=()=>{page=1;render()};
 $('clear').onclick=$('showAll').onclick=reset;
 const query=new URLSearchParams(location.search);
 if(Object.hasOwn(filters,query.get('scope')))scope=query.get('scope');
 if(Object.hasOwn(titles,query.get('suite')))suite.value=query.get('suite');
 term.value=query.get('q')||'';
 if(/^\d+$/.test(query.get('page')))page=+query.get('page');
 render();
 const task=query.get('id');
 if(task!==null&&/^\d+$/.test(task)&&catalog[+task])show(catalog[+task]);
})();
