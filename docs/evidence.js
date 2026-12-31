'use strict';
(()=>{
 const captions={
  lab:'원통과 왼쪽 패드 사이의 접촉점은 하나다. 그 힘을 가장 가까운 세 점이 나눠 받는다. 오른쪽 그림은 원통이 패드와 겹친 좁은 띠를 따라 힘을 배분한 추정치다.',
  O1:'원본 캔의 충돌 형상에는 상자 모양의 부품이 쓰인다. 오른쪽 패드의 네 점에 걸린 힘이 11개 측정점으로 나뉜다. 추정한 접촉면에는 이 단순화한 형상이 반영된다.',
  K2:'책의 평평한 면이 패드 전역과 겹쳐도 물리 엔진은 네 점에서 힘을 계산했다. 접촉면 전체가 균일한 압력을 받았다고 단정할 수 없다.',
  G2:'접시를 밀 때 왼쪽 손가락 몸체에 27.84 N의 합력이 걸렸다. 손끝 패드는 닿지 않아 0 N이었다. 손가락 몸체에 걸린 힘을 패드로 옮겨 그리지 않는다.'
 };
 SkillForce.legend($('exampleScale'));
 function show(key){
  const e=CONTACT_EXAMPLES[key],s=e.side;
  const views=['Source','Map','Face'];
  update('exampleWhen',(s?'오른쪽':'왼쪽')+' 패드  ·  '+(e.tick/100).toFixed(2)+'초  ·  ΣFz '+e.sum_N[2].toFixed(3)+' N');
  views.forEach((name,k)=>{
   const cv=$('drawing'+name);
   const n=k===0?e.hits.length:e.count[k];
   const txt=k===2&&key==='G2'?'해당 없음':n.toLocaleString('ko')+(k===2?'칸':'점');
   update('count'+name,txt);
   const xy=k===0?e.hits.map(x=>[...x,true]):[];
   SkillForce.draw(cv,from64(e.f[k],Float32Array),s,{kind:['cells','skill','patch'][k],sites:e.sites,keys:false,vectors:false,oblique:false,hits:xy});
   cv.setAttribute('aria-label',cv.parentNode.querySelector('figcaption').textContent+' · '+cv.parentNode.querySelector('p').textContent);
  });
  update('exampleCaption',captions[key]);$('exampleLink').href='index.html?scene='+key+'&contact=1#streams';
 }
 function update(id,s){$(id).textContent=s}
 bind('#exampleChoice',show);show('lab')
})();
