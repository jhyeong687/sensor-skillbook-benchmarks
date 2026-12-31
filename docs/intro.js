'use strict';
(()=>{
const byCode=c=>PANEL.tasks.find(t=>t.code===c),set=(k,v)=>{$(k).textContent=v};
const entries=[
 ['시야와 가림',['S1','S2'],'그릇이 서랍 안에 있으면 시점을 바꿔야 할까?','같은 검은 그릇을 같은 접시에 놓는다. 시작 위치를 탁자 중앙과 서랍 안으로 나눠서 외부 카메라와 손목 영상이 언제 서로를 보완할 수 있는지 살펴본다.','서랍 장면에서는 시작할 때 손목에서 그릇이 보인 시연이 10개 중 0개였다. 접근 경로와 주변 배치도 함께 달라진다.'],
 ['물체와 파지',['O1','O2'],'같은 바구니에 넣어도 잡는 방식은 같을까?','수프 캔과 크림치즈 상자는 목적지가 같다. 집어 올릴 때 양쪽 손가락에 걸리는 힘과 눌림 분포를 비교하기 좋다.','두 과제 모두 10번 전부 양쪽 접촉이 있었다. 물체는 질량과 충돌 형상까지 달라서 모양의 효과만 분리할 수는 없다.'],
 ['밀기와 당기기',['G1','G2','K1'],'패드에 힘이 없으면 물체를 놓친 걸까?','직선 서랍, 접시 밀기, 회전문 열기를 묶었다. 손가락 몸체로 걸거나 미는 경우에도 양쪽 힘을 요구하는 규칙이 맞는지 확인한다.','30개 시연에서 두 패드가 동시에 외부에 닿은 경우는 한 번도 없었다. 그중 28개는 원래 목표를 만족했다.'],
 ['정렬과 삽입',['G4','K2'],'목표에 가까워질수록 깊이가 잘 보일까?','와인병을 랙에 놓는 과제와 책을 정리함에 넣는 과제에서 손목 깊이가 사라지는 구간을 확인한다. 정밀 삽입은 M3L에서도 별도로 본다.','첫 접촉 때 와인병의 유효 깊이 픽셀 중앙값은 195mm 제한에서 0개, 70mm 제한에서 1,876.5개였다.'],
 ['단계 전환',['G3','L1','L2'],'누르기와 옮기기에 같은 정보를 계속 받아야 할까?','스토브를 켜는 짧은 동작을 기준으로 모카포트를 옮기거나 그릇을 넣고 서랍까지 닫는 과제를 더했다. 소리와 파지 정보를 서로 다른 시점에 요청할 근거를 살핀다.','성공 조건이 여러 개여도 완료 순서를 보장하지는 않는다. 사건 시각과 마지막 성공 판정을 따로 기록한다.'],
 ['온도 대조군',['T1','T2','T3'],'같은 화면에서 온도만 바꾸면 선택도 바뀔까?','원래 지시는 앞·가운데·뒤를 지정한다. 별도 실험에서만 가장 따뜻한 그릇을 고르게 했다. 같은 초기 화면에 온도 위치를 바꿔서 색이나 순서로 답을 맞히기 어렵게 했다.','50개 배치에 세 조건씩 배정했다. 특정 위치만 고르면 150번 중 50번만 맞는다. 원본 LIBERO의 공식 점수와 분리한다.']
];
let chosen=0,run=!window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const inView=new Set();
const io=new IntersectionObserver(rows=>{for(let {target:v,isIntersecting:ok} of rows){if(ok)inView.add(v);else inView.delete(v);refresh(v)}},{threshold:.08});
function refresh(v){
 if(!run||document.hidden||!inView.has(v)||v.dataset.manual==="hold"){v.pause();return}
 if(!v.getAttribute('src'))v.src='media/preview/'+v.dataset.short+'.mp4';
 v.muted=true;v.play().catch(()=>{});
}
function watch(v){v.loop=true;v.muted=true;v.playsInline=true;io.observe(v)}
function update(){set('reelsToggle',run?'Ⅱ  미리보기 멈추기':'▶  미리보기 재생');$('reelsToggle').setAttribute('aria-pressed',String(run));$$('video[data-short]').forEach(refresh)}
$('reelsToggle').onclick=()=>{run=!run;update()};
document.addEventListener('visibilitychange',update);
$$('.reelGrid video,.traceMedia video,#rawCompare').forEach(watch);
$('comparePlay').onclick=()=>{
 const v=$('rawCompare');v.dataset.manual=v.paused?'go':'hold';
 if(!run&&v.paused){run=true;update()}
 refresh(v);
};
function pair(i){
 chosen=i;const [tag,ids,q,reason,caveat]=entries[i];
 set('focusFamily',ids.join('   /   '));set('focusQuestion',q);set('focusReason',reason);set('focusCaveat',caveat);
 $('focusMore').href='tasks.html?case='+ids[0];$('focusMore').textContent='시연과 판단 기준 ↗';
 $$('#designPicks button').forEach((b,n)=>b.setAttribute('aria-pressed',String(i===n)));
 for(const v of $$('#pairedClips video')){io.unobserve(v);v.pause();inView.delete(v)}
 $('pairedClips').style.setProperty('--n',ids.length);
 $('pairedClips').innerHTML=ids.map(s=>'<a href="tasks.html?case='+s+'"><video muted loop playsinline data-short="'+s+'" preload="none" poster="media/preview/'+s+'.webp" aria-hidden="true"></video><b>'+s+' · '+byCode(s).label_ko+' ↗</b></a>').join('');
 $$('#pairedClips video').forEach(watch);
}
$('designPicks').innerHTML=entries.map(([label],j)=>'<button>'+label+'</button>').join('');
$$('#designPicks button').forEach((b,i)=>b.onclick=()=>pair(i));
$('taskIndex').innerHTML=entries.map(([label,ids])=>'<div><b>'+label+'</b>'+ids.map(id=>'<a href="tasks.html?case='+id+'"><i>'+id+'</i>'+byCode(id).label_ko+' <span>↗</span></a>').join('')+'</div>').join('');
const cols=['외부 A','외부 B','손목 영상','깊이','촉각','열화상','소리'];
const data=[['공개 LIBERO','tasks.html', '1111121'],['열 조건을 바꾼 그릇','#heat','1222212'],['M3L 정밀 삽입','touch.html?clip=20100','1222122'],['화학 실험대 확장','#assay','1212111']];
$('roleMatrix').innerHTML='<thead><tr><th>장면</th>'+cols.map(c=>'<th>'+c+'</th>').join('')+'</tr></thead><tbody>'+data.map(([title,url,code])=>'<tr><th><a href="'+url+'">'+title+' ↗</a></th>'+[...code].map(t=>'<td>'+(t==='0'?'—':'<i class="'+(t==='1'?'use':'ctrl')+'" role="img" aria-label="'+(t==='1'?'검증할 신호':'대조용')+'"></i>')+'</td>').join('')+'</tr>').join('')+'</tbody>';
pair(0);update();
})();
