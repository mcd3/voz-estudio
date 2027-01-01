'use strict';
(()=>{
 const list=$('vx-list'), fields=['gender','region','category'], key='voz-estudio-favoritas-v1';
 const favorites=new Set(JSON.parse(localStorage.getItem(key)||'[]'));
 const normalize=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
 let items=[], onlyStars=false;
 function init(){
   items=voices.filter(v=>v.collection==='estudio30'&&v.status==='ready').sort((a,b)=>a.name.localeCompare(b.name,'es'));
   for(const field of fields){
     const select=$('vx-'+field), old=select.value;
     select.length=1;
     for(const value of [...new Set(items.map(v=>v[field]))].sort((a,b)=>a.localeCompare(b,'es'))) select.add(new Option(value,value));
     select.value=old;
     if(select.selectedIndex<0)select.selectedIndex=0;
   }
   render();
 }
 function stop(){list.querySelectorAll('audio').forEach(a=>a.pause());}
 function render(){
   const query=normalize($('vx-query').value);
   const filtered=items.filter(v=>(!onlyStars||favorites.has(v.id))&&fields.every(f=>!$('vx-'+f).value||v[f]===$('vx-'+f).value)&&normalize([v.name,v.tone,v.category,v.region,v.gender].join(' ')).includes(query));
   $('vx-count').textContent=filtered.length+' de '+items.length+' voces';
   $('vx-stars').textContent='★ Favoritas ('+items.filter(v=>favorites.has(v.id)).length+')';
   $('vx-stars').setAttribute('aria-pressed',String(onlyStars));
   stop();
   list.innerHTML=filtered.map(v=>{
     const star=favorites.has(v.id), name=escapeHTML(v.name);
     return `<article class="card vx-item" data-id="${v.id}">
       <div class="vx-head"><span class="vx-letter">${name[0]}</span><div><h3>${name}</h3><small>${escapeHTML(v.gender)} · ${escapeHTML(v.region)}</small></div>
       <button class="vx-star" aria-label="Favorita: ${name}" aria-pressed="${star}">${star?'★':'☆'}</button></div>
       <p>${escapeHTML(v.tone)}</p>
       <audio preload="none" controls aria-label="Escuchar a ${name}" src="/api/voices/${v.id}/reference"></audio>
       <div class="vx-foot"><span class="pill">${escapeHTML(v.category)}</span><button class="text-button vx-use">Elegir ${name} ↗</button></div>
     </article>`;
   }).join('')||'<p class="empty">No hay voces con estos filtros. Prueba a limpiarlos o marca una voz con la estrella.</p>';
 }
 list.addEventListener('play',e=>list.querySelectorAll('audio').forEach(a=>{if(a!==e.target)a.pause()}),true);
 list.onclick=e=>{
   const card=e.target.closest('article');
   if(!card)return;
   const id=card.dataset.id;
   if(e.target.matches('.vx-star')){
     const star=!favorites.has(id);
     if(star)favorites.add(id);else favorites.delete(id);
     localStorage.setItem(key,JSON.stringify([...favorites]));
     if(onlyStars)return render();
     e.target.setAttribute('aria-pressed',String(star));
     e.target.textContent=star?'★':'☆';
     $('vx-stars').textContent='★ Favoritas ('+items.filter(v=>favorites.has(v.id)).length+')';
   }
   if(e.target.matches('.vx-use')){
     if(usesCustomVoice()){$('gen-source').value='clone';$('gen-source').onchange();}
     $('voice').value=id;
     $('voice').onchange();
     $('gen-language').value='Spanish';
     location.hash='generar';
     window.scrollTo(0,0);
   }
 };
 $('vx-query').oninput=render;
 for(const f of fields)$('vx-'+f).onchange=render;
 $('vx-stars').onclick=()=>{onlyStars=!onlyStars;render()};
 $('vx-clear').onclick=()=>{onlyStars=false;$('vx-query').value='';for(const f of fields)$('vx-'+f).value='';render()};
 window.addEventListener('hashchange',()=>{if(page!=='catalogo')stop()});
 window.addEventListener('voices-updated',init);
 init();
})();
