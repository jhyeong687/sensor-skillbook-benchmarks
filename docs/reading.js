'use strict';
(()=>{
 // Direct links into the technical notes should work before or after navigation.
 function reveal(hash){
   if(!hash||hash[0]!=='#')return;
   const target=document.getElementById(hash.slice(1));
   if(!target)return;
   let p=target.parentElement,changed=false;
   while(p){
     if(p.tagName==='DETAILS'&&!p.open){p.open=true;changed=true}
     p=p.parentElement
   }
   if(changed)requestAnimationFrame(()=>target.scrollIntoView({block:'start',behavior:'instant'}))
 }
 addEventListener('hashchange',()=>reveal(location.hash));
 document.addEventListener('click',e=>{
   const a=e.target.closest('a[href^="#"]');
   if(a&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&!e.altKey)reveal(a.hash)
 });
 document.querySelectorAll('details.paperFold').forEach(f=>f.addEventListener('toggle',()=>{
   if(f.open)requestAnimationFrame(()=>dispatchEvent(new Event('resize')))
 }));
 reveal(location.hash);
})();
