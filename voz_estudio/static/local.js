(()=>{
 const el=id=>document.getElementById(id), v=el('localVoice'), t=el('asrText');
 if(!['127.0.0.1','localhost'].includes(location.hostname))return;
 el('navLocal').hidden=false;
 async function call(path,opts={}){
   const r=await fetch('/api/local/'+path,{...opts,headers:{'X-Voz-Local':'1'}});
   const data=await r.json();
   if(!r.ok)throw Error(data.detail||'Error local');
   return data;
 }
 async function refresh(){
   if(location.hash!=='#directo')return;
   try{
    const list=await call('voces'), old=v.value;
    v.replaceChildren();
    for(const [key,name] of Object.entries(list).sort((a,b)=>a[1].localeCompare(b[1])))
      v.add(new Option(name+' · '+key.slice(0,6),key,false,key===old||(!old&&name==='Luna Andaluza')));
   }catch(e){el('liveMsg').textContent=e.message}
 }
 addEventListener('hashchange',refresh);refresh();
 el('openVoice').onclick=async()=>{
   if(!v.value)return;
   try{await call('directo/'+v.value,{method:'POST'});el('liveMsg').textContent='Abriendo Seed-VC en otra ventana. Espera a que se active Iniciar.'}
   catch(e){el('liveMsg').textContent=e.message}
 };
 el('asrStart').onclick=async function(){
   const f=el('localFile').files[0], msg=el('asrMsg');
   if(!f||f.size>524288000){msg.textContent='Elige un audio de hasta 500 MB.';return}
   if(t.value&&!confirm('¿Sustituir la transcripción actual?'))return;
   const body=new FormData();body.append('audio',f);
   this.disabled=t.readOnly=true;msg.textContent='Transcribiendo…';
   try{t.value=(await call('texto',{method:'POST',body})).texto;msg.textContent=t.value?'Texto listo.':'No se detectó voz.'}
   catch(e){msg.textContent=e.message}finally{this.disabled=t.readOnly=false}
 };
 el('saveTxt').onclick=()=>{
   if(!t.value)return;
   const a=document.createElement('a');a.download='transcripcion.txt';
   a.href=URL.createObjectURL(new Blob([t.value],{type:'text/plain;charset=utf-8'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
 };
 el('passTxt').onclick=()=>{
   if(!t.value)return;
   const dest=el('text'), next=[dest.value,t.value].filter(Boolean).join('\n');
   if(next.length>50000){el('asrMsg').textContent='El resultado supera los 50.000 caracteres.';return}
   dest.value=next;dest.dispatchEvent(new Event('input',{bubbles:true}));location.hash='generar'
 };
})();
