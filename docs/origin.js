/* Each pane uses one original-physics video. They are different tasks, not
   time-aligned demonstrations. Switching cameras keeps each video's own clock. */
'use strict';
(()=>{
 const data=window.SensingExamples.origin;
 const $=id=>document.getElementById(id);
 const root='https://github.com/Lifelong-Robot-Learning/LIBERO/blob/8f1084e3132a39270c3a13ebe37270a43ece2a01/libero/libero/bddl_files/';
 const pairs={
  spatial:[
   [['S1','탁자 중앙'],['S2','위 서랍 안']],
   '그릇이 서랍 안에 있다면?',
   '두 과제 모두 검은 그릇을 접시 위에 놓으면 성공입니다. 탁자 중앙과 열린 서랍 안에서는 그릇을 가리는 물체와 손의 접근 경로가 달라집니다.',
   '외부 영상에 손이 겹칠 때, 어느 순간에 손목 영상을 요청하면 좋을까요?'
  ],
  object:[
   [['O1','수프 캔'],['O2','크림치즈 상자']],
   '캔 대신 상자를 든다면?',
   '두 물체의 목적지는 같은 바구니입니다. 둥근 캔과 각진 상자는 모양과 질량이 달라 패드가 닿는 위치와 하중이 달라질 수 있습니다.',
   '집게를 닫을 때와 물체를 들어 올릴 때, 어느 쪽에서 촉각을 먼저 확인하면 좋을까요?'
  ],
  goal:[
   [['G1','서랍 열기'],['G2','접시 밀기']],
   '같은 주방에서 할 일이 바뀐다면?',
   '서랍을 열려면 손잡이를 당기고, 접시를 옮기려면 가장자리를 밉니다. 손가락 옆면이 닿으면 안쪽 패드에는 힘이 걸리지 않을 수도 있습니다.',
   '패드가 조용할 때, 물체가 움직였는지 어느 카메라로 확인하면 좋을까요?'
  ],
  long:[
   [['L1','스토브와 모카포트'],['L2','그릇과 서랍']],
   '한 지시에 여러 동작이 이어진다면?',
   '스토브를 켜고 모카포트를 올리거나, 그릇을 넣고 서랍을 닫습니다. 한 지시 안에서 닿는 물체와 조작 방법이 바뀝니다.',
   '집을 때와 내려놓을 때, 같은 입력을 계속 받아야 할까요?'
  ]
 };
 const panes=[...document.querySelectorAll('.pairClip')];
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 let playing=!reduced.matches,visible=false,requested=false;
 const toggle=$('pairPlay');
 function turn(){
  for(const a of panes){
   const v=a.querySelector('video');
   if(visible&&requested&&!v.hasAttribute('src')){
    const file=data[a.dataset.task].video;
    v.muted=true;v.preload='auto';
    v.onerror=()=>{
     if(!v.isConnected||!v.getAttribute('src')?.startsWith('media/hd/'))return;
     v.src='media/sync/'+file+'?v=53';v.load();turn();
    };
    v.src='media/hd/'+file+'?v=531';v.load();
   }
   if(!visible||!playing||document.hidden)v.pause();
   else if(v.paused&&v.hasAttribute('src')){
    v.play().catch(e=>{
     if(e.name==='NotAllowedError'){playing=false;turn()}
    });
   }
  }
  toggle.textContent=playing?'일시정지':'재생';
  toggle.setAttribute('aria-label','두 시연 '+toggle.textContent);
 }
 function setPair(name){
  const [rows,title,text,question]=pairs[name];
  $('pairHeading').textContent=title;
  $('pairText').textContent=text;
  $('pairAsk').textContent=question;
  for(const b of $('contrasts').children)b.setAttribute('aria-pressed',String(b.dataset.pair===name));
  for(const [i,anchor] of panes.entries()){
   const [code,label]=rows[i],meta=data[code],before=anchor.querySelector('video');
   if(anchor.dataset.task===code)continue;
   anchor.dataset.task=code;
   anchor.href='index.html?scene='+code+'&geometry=stock&contact=1#streams';
   const link=$('proof'+i);
   link.textContent=code+' ↗';link.href=root+meta.suite+'/'+meta.task+'.bddl';
   link.title=meta.task;
   const cap=anchor.querySelector('span');
   const strong=document.createElement('b'),arrow=document.createElement('i');
   strong.textContent=code;arrow.textContent='↘';arrow.setAttribute('aria-hidden','true');
   cap.replaceChildren(strong,' '+label+' ',arrow);
   anchor.querySelector('img').src=meta.thumb;
   const v=before.cloneNode(false);
   v.removeAttribute('src');v.removeAttribute('data-ready');
   v.onloadeddata=()=>v.dataset.ready='yes';
   v.muted=true;before.pause();before.replaceWith(v);
  }
  turn();
 }
 for(const b of $('contrasts').children)b.onclick=()=>setPair(b.dataset.pair);
 for(const b of $('pairView').children)b.onclick=()=>{
  $('pairFilms').dataset.angle=b.dataset.angle;
  for(const node of $('pairView').children)node.setAttribute('aria-pressed',String(node===b));
 };
 toggle.onclick=()=>{playing=!playing;turn()};
 reduced.addEventListener?.('change',e=>{if(e.matches){playing=false;turn()}});
 document.addEventListener('visibilitychange',turn);
 setPair('spatial');
 new IntersectionObserver(([e])=>{
  visible=e.isIntersecting;
  if(visible)requested=true;
  turn();
 },{rootMargin:'60px 0px'}).observe($('pairFilms'));
})();
