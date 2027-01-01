(()=>{
 const field=document.querySelector('#text')
 if(!field||!['localhost','127.0.0.1'].includes(location.hostname))return
 const box=document.createElement('div')
 box.style='margin:10px 0;line-height:1.55'
 box.innerHTML='<button class="secondary" type="button">Dictar</button> <small role="status">Español · TinyASR local</small><p style="white-space:pre-wrap;max-height:160px;overflow:auto"></p><button class="secondary" type="button" hidden>Insertar al final</button> <button class="secondary" type="button" hidden>Cerrar vista previa</button>'
 const file=document.createElement('small')
 file.style='display:block;overflow-wrap:anywhere'
 const choice=document.createElement('label')
 choice.style='display:block;margin:8px 0'
 choice.innerHTML='<input type="checkbox"> Guardar micrófono (WAV) y generar con la voz seleccionada (MP3) al detener · sin reproducción'
 const pair=choice.querySelector('input')
 const results=document.createElement('div')
 results.style='font-size:13px'
 box.append(choice,file,results)
 async function synth(text,options){
   const line=document.createElement('div')
   results.append(line)
   try{
     while(text.trim()){
       const n=text.length<=49000?text.length:Math.max(1,text.lastIndexOf(' ',49000)>0?text.lastIndexOf(' ',49000):49000)
       line.textContent='Generando MP3 en el historial…'
       let r=await api('/api/recordings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...options,text:text.slice(0,n)})})
       text=text.slice(n)
       while(['queued','loading','generating'].includes(r.status)){
         await new Promise(resolve=>setTimeout(resolve,1500))
         r=await api('/api/recordings/'+r.id)
       }
       if(r.status!=='completed')throw Error(r.error||'Generación interrumpida')
       const link=document.createElement('a')
       link.href='/api/recordings/'+r.id+'/audio?download=true'
       link.textContent='Descargar MP3 · '+r.filename
       link.style.display='block'
       line.before(link)
     }
     line.textContent='Voz guardada en el historial'
   }catch(e){line.textContent='Revisa el historial de voz · '+e.message}
 }
 const liveLabel=document.createElement('label')
 liveLabel.style='display:block;margin:10px 0'
 liveLabel.innerHTML='<input type="checkbox" id="voz-directa"> Escuchar en directo con la voz elegida · usa auriculares'
 const live=liveLabel.firstChild
 const mute=document.createElement('button'),info=document.createElement('small')
 mute.type='button';mute.className='secondary';mute.textContent='Cortar reproducción';mute.hidden=true
 info.style='display:block;margin:6px 0'
 choice.before(liveLabel,info,mute)
 live.onchange=()=>{if(live.checked)pair.checked=false}
 pair.onchange=()=>{if(pair.checked)live.checked=false}
 function monitor(settings){
   mute.onclick?.()
   const out=new AudioContext({sampleRate:24000}),controller=new AbortController()
   let serial=Promise.resolve(),end=0,ended=false,waiting=0
   function cancel(message){
     if(ended)return
     ended=true;controller.abort();out.close();mute.hidden=true;info.textContent=message
   }
   mute.hidden=false;mute.onclick=()=>cancel('Reproducción detenida')
   info.textContent='Haz una pausa al terminar cada frase.'
   out.resume().catch(()=>cancel('No se pudo activar la salida de audio'))
   async function speak(text,attempt=0){
     if(ended)return
     if(settings.language==='Spanish')text=text.replace(/(\d+)\s*€\s*,\s*(\d{2})\s*céntimos/gi,'$1 euros con $2 céntimos').replace(/(\d+)\s*€/g,'$1 euros')
     info.textContent='Generando voz…'
     const seed=attempt?3:(settings.voice_id&&settings.seed===42?1:settings.seed)
     const max_new_tokens=Math.min(settings.max_new_tokens,Math.max(128,Math.ceil(text.length*2.5+70)))
     const response=await fetch('/api/agora/speech',{method:'POST',signal:controller.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({...settings,text,seed,max_new_tokens,force_reload:false})})
     if(!response.ok)throw Error('Comprueba la voz y el modelo seleccionados ('+response.status+')')
     const reader=response.body.getReader()
     let extra=null,started=false,quiet=0
     while(!ended){
       const {done,value}=await reader.read()
       if(done)break
       const data=new Uint8Array(value.length+(extra===null?0:1))
       if(extra!==null)data[0]=extra
       data.set(value,data.length-value.length)
       extra=data.length%2?data[data.length-1]:null
       const pcm=new Int16Array(data.buffer,0,data.length>>1)
       if(!pcm.length)continue
       let i=0
       let power=0
       for(const v of pcm)power+=v*v
       if(power/pcm.length<10000){
         quiet+=pcm.length
         if(!started&&quiet>48000){
           await reader.cancel()
           if(!attempt)return speak(text,1)
           info.textContent='Sin voz detectada. Prueba otra voz o frase.'
           return
         }
         if(started&&quiet>57600){await reader.cancel();break}
         if(!started)continue
       }else quiet=0
       if(!started){
         while(i<pcm.length&&Math.abs(pcm[i])<55)i++
         if(i===pcm.length)continue
         i=Math.max(0,i-2400);started=true
       }
       const buf=out.createBuffer(1,pcm.length-i,24000),dest=buf.getChannelData(0)
       for(let j=0;j<dest.length;j++)dest[j]=pcm[i+j]/32768
       const src=out.createBufferSource()
       src.buffer=buf;src.connect(out.destination)
       end=Math.max(out.currentTime+0.035,end);src.start(end);end+=buf.duration
       const until=end
       src.onended=()=>{if(!ended&&until===end)info.textContent=waiting?'Generando voz…':'Esperando otra frase…'}
       info.textContent='Reproduciendo · '+waiting+' en cola'
     }
     if(!started&&!ended)info.textContent='No llegó voz. Prueba con otra frase.'
   }
   return {push(text){
     while(text.trim()&&!ended){
       if(waiting>=3||end-out.currentTime>8){cancel('Demasiado retraso. El dictado continúa sin reproducción.');return}
       const n=text.length<=590?text.length:(text.lastIndexOf(' ',590)>0?text.lastIndexOf(' ',590):590)
       const phrase=text.slice(0,n).trim();text=text.slice(n);waiting++
       serial=serial.then(()=>{waiting--;return speak(phrase)}).catch(e=>cancel(e.message))
     }
   },finish(){serial.then(()=>{if(!ended)setTimeout(()=>cancel('Reproducción terminada'),Math.max(0,end-out.currentTime)*1000+250)})},cancel}
 }

 field.after(box)
 const [btn,add,clear]=box.querySelectorAll('button'), status=box.querySelector('small'), preview=box.querySelector('p')
 let stop
 clear.onclick=()=>{preview.textContent='';add.hidden=clear.hidden=true;btn.disabled=false;status.textContent='Español · TinyASR local'}
 add.onclick=()=>{
   const value=[field.value.trimEnd(),preview.textContent].filter(Boolean).join(' ')
   if(value.length>field.maxLength){status.textContent='El texto supera el límite. El TXT conserva el dictado completo.';return}
   field.value=value;field.dispatchEvent(new Event('input',{bubbles:true}));clear.click();field.focus()
 }
 btn.onclick=async()=>{
   if(stop){stop();return}
   mute.onclick?.();info.textContent=''
   const settings=live.checked?generationOptions():null
   const options=pair.checked?generationOptions():null
   if(settings&&settings.voice_id===''){status.textContent='Selecciona una voz antes de dictar';return}
   let player
   if(options&&options.voice_id===''){status.textContent='Selecciona una voz antes de dictar';return}
   live.disabled=pair.disabled=true
   file.textContent='';btn.disabled=true;status.textContent='Preparando micrófono…'
   let ctx,stream,node,token='',queue=Promise.resolve(),closed=false,confirmed=''
   async function send(data,finish=false){
     const r=await fetch('/api/dictar?token='+token+'&finish='+finish+'&record='+!!options,{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:data,signal:AbortSignal.timeout(8000)})
     if(!r.ok)throw Error(r.status===409?'Dictado ocupado o caducado':'TinyASR no disponible')
     const res=await r.json();token=res.token;if(res.confirmed)confirmed+=(confirmed?' ':'')+res.confirmed
     if(res.confirmed&&!finish)player?.push(res.confirmed)
     const text=confirmed+(confirmed&&res.pending?' ':'')+res.pending
     preview.textContent=finish?text:text.slice(-3500);preview.scrollTop=preview.scrollHeight
     file.textContent='TXT local · VozEstudio-Completo/data/Transcripciones/'+res.filename+(options?' · WAV en la misma carpeta':'')
   }
   function close(msg){
     if(closed)return
     closed=true;live.disabled=pair.disabled=false;stream?.getTracks().forEach(t=>t.stop());ctx?.close();stop=null
     status.textContent=msg;btn.textContent='Dictar';btn.disabled=!!preview.textContent;add.hidden=clear.hidden=!btn.disabled
   }
   try{
     if(settings)player=monitor(settings)
     ctx=new AudioContext({sampleRate:16000});await ctx.resume()
     await ctx.audioWorklet.addModule('/static/captura.js')
     stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1}})
     await send(new ArrayBuffer(0))
     node=new AudioWorkletNode(ctx,'dictado')
     node.port.onmessage=({data})=>{
       queue=queue.then(async()=>{
         if(closed)return
         if(data===null){await send(new ArrayBuffer(0),true);close(preview.textContent?'Revisa el dictado':'No se detectó voz');player?.finish();if(options&&confirmed)synth(confirmed,options)}
         else if(data.length)await send(data)
       }).catch(e=>{player?.cancel('');close(e.message)})
     }
     ctx.createMediaStreamSource(stream).connect(node).connect(ctx.destination)
     stop=()=>{player?.cancel('Reproducción detenida');btn.disabled=true;status.textContent='Finalizando…';node.port.postMessage('fin');stream.getTracks().forEach(t=>t.stop())}
     stream.getAudioTracks()[0].onended=()=>stop?.()
     btn.textContent='Detener';btn.disabled=false;status.textContent='Escuchando · guardado automático'
   }catch(e){player?.cancel('');close(e.name==='NotAllowedError'?'Permite el micrófono en el navegador':e.message)}
 }
})()
