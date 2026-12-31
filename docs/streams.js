'use strict';
/* Kept local so the same viewer can also open from file:// on a Mac. */
const SkillTracks=(()=>{
 const data=new Map(),pending=new Map();
 const names={object:'삽입 핀',floor:'바닥',table:'탁자',wooden_cabinet_1_cabinet_middle:'가운데 서랍',plate_1_main:'접시',flat_stove_1_button:'스토브 스위치',
 wine_bottle_1_main:'와인병',wine_rack_1_main:'와인 랙',microwave_1_microdoorroot:'전자레인지 문',black_book_1_main:'검은 책',desk_caddy_1_main:'책 정리함',moka_pot_1_main:'모카포트',
 white_cabinet_1_cabinet_bottom:'아래 서랍',alphabet_soup_1_main:'수프 캔',basket_1_main:'바구니',cream_cheese_1_main:'크림치즈 상자',tomato_sauce_1_main:'토마토소스',
 akita_black_bowl_1_main:'검은 그릇 1',akita_black_bowl_2_main:'검은 그릇 2',akita_black_bowl_3_main:'검은 그릇 3',
 wooden_cabinet_1_base:'나무장',wooden_cabinet_1_cabinet_top:'위 서랍',sample_cell_1_main:'시료 용기',meter_dock_1_plunger:'측정 버튼'};
 function prepare(a){
   a.idx=from64(a.cells,Uint16Array);a.f=from64(a.xyz,Float32Array);
   if(a.idx.length*3!==a.f.length||a.ofs.at(-1)!==a.idx.length)throw Error('손끝 격자의 길이가 다릅니다.');
   a.read=(i,buf=new Float32Array(6144))=>{
     buf.fill(0);for(let j=a.ofs[i];j<a.ofs[i+1];j++){
       const x=3*a.idx[j],q=3*j;
       buf[x]=a.f[q];buf[x+1]=a.f[q+1];buf[x+2]=a.f[q+2];
     }return buf
   };
   delete a.cells;delete a.xyz;
 }
 window.ssRead=(id,b64)=>{
  const item=pending.get(id);
  if(!item)return;
  (async()=>{
   try{
    const bytes=from64(b64,Uint8Array);
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    const d=await new Response(stream).json();
    prepare(d.cells);if(d.native)prepare(d.native);
    if(d.samples){
      prepare(d.samples.cells);
      d.samples.outside=from64(d.samples.outside,Float32Array);
      d.samples.names=d.names;
      if(d.samples.outside.length!==3*d.samples.n)throw Error('손의 접촉 시각을 확인해 주세요.');
    }
    if(d.arrows){
      d.arrows.segments=from64(d.arrows.segments,Float32Array);
      if(d.arrows.segments.length!==15*d.arrows.ofs.at(-1))throw Error('힘 화살표의 길이가 다릅니다.');
    }
    if(d.hits){
      d.hits.points=from64(d.hits.points,Float32Array);
      if(d.hits.points.length!==15*d.hits.ofs.at(-1))throw Error('원본 접촉점의 길이가 다릅니다.');
    }
    if(d.xyz77){
      const n=d.samples?.n??d.n;
      d.xyz77=from64(d.xyz77,Float32Array);
      if(d.xyz77.length!==n*462||d.sites.length!==77)throw Error('77점 기록의 길이가 다릅니다.');
      d.read77=t=>d.xyz77.subarray(t*462,(t+1)*462);
    }
    if(d.heat)d.heat=from64(d.heat,Int16Array);
    if(d.audio)d.audio=from64(d.audio,Int16Array);
    if(data.size>=7)data.delete(data.keys().next().value);
    data.set(id,d);item.resolve(d)
   }catch(e){item.reject(e)}finally{pending.delete(id)}
  })();
 };
 function load(id){
  if(data.has(id))return Promise.resolve(data.get(id));
  if(pending.has(id))return pending.get(id).p;
  if(!/^[a-zA-Z0-9_]+$/.test(id))return Promise.reject(Error('잘못된 기록 이름'));
  const s=document.createElement('script'),q={};
  q.p=new Promise((resolve,reject)=>Object.assign(q,{resolve,reject}));
  pending.set(id,q);
  s.src=(id.startsWith('pad_')?'data/actual/'+id.slice(4):id.startsWith('patch_')?'data/patch/'+id.slice(6):'data/sync/'+id)+'.js?v=sb77b';
  s.onload=()=>s.remove();
  s.onerror=()=>{s.remove();pending.delete(id);q.reject(Error('기록을 읽지 못했습니다.'))};
  document.head.append(s);
  return q.p
 }
 function name(d,k){
  const v=d.names[k];if(!v)return '물체 '+k;
  return names[v]||(/^(gripper|robot)/.test(v)?'로봇 자체':v.replace(/_main$/,'').replaceAll('_',' '));
 }
 function partners(d,i){
  const r=d.events[i],labels=v=>v.map(k=>name(d,k)).join('·');
  return [labels(r[0]),labels(r[1]),labels(r[2]),labels(r[3]),!!r[4]];
 }
 function detail(d,i,edges=false){
  const q=partners(d,i),part=[];
  for(let k=0;k<4;k++)if(q[k])part.push(['왼쪽 패드','오른쪽 패드','패드 바깥 손가락','손바닥'][k]+' ↔ '+q[k]);
  if(q[4])part.push('로봇 내부 패드 접촉');
  if(d.flags?.[i]?.slice(0,2).some(Boolean))part.push('패드 모서리·뒷면 포함');
  if(edges&&d.flags?.[i]?.slice(2).some(Boolean))part.push('경계 칸으로 제한');
  return part.join('  /  ')||'손과 물체가 닿지 않은 시점'
 }
 return {load,partners,detail,name}
})();
