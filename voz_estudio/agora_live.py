"""Extensión opcional de Voz Estudio: síntesis efímera, sin historial ni MP3."""
import asyncio
import concurrent.futures
import threading
import uuid
import numpy as np
from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse


def mount(app, *, engine, generation_pool, store, validate, model_path,
          cancel_flags, jobs_lock, design_jobs, shutting_down, RequestModel):
    @app.get('/api/agora/capabilities')
    def capabilities():
        return {'ephemeral':True,'format':'s16le','sample_rate':24000,'channels':1,
                'cancel_on_disconnect':True,'history':False}

    @app.post('/api/agora/speech')
    async def speech(request: Request, body: RequestModel):
        text=body.text.strip()
        if not text or len(text)>600:
            raise HTTPException(422,'La síntesis temporal admite entre 1 y 600 caracteres')
        spec=validate(body.model,body.language,body.speaker,body.instruct)
        if model_path(store.MODEL_CACHE,body.model) is None:
            raise HTTPException(409,'Modelo no instalado')
        voice=None
        if spec['kind']=='base':
            if not body.voice_id: raise HTTPException(422,'Selecciona una voz guardada')
            voice=store.read_json(store.voice_path(body.voice_id))
            if voice.get('status')!='ready': raise HTTPException(409,'La voz no está lista')
        flag=threading.Event()
        queue=asyncio.Queue(maxsize=8)
        loop=asyncio.get_running_loop()
        identifier=uuid.uuid4().hex
        options=body.model_dump(exclude={'text','voice_id','force_reload'})

        def emit(kind,data=None):
            if flag.is_set() or loop.is_closed(): return False
            future=asyncio.run_coroutine_threadsafe(queue.put((kind,data)),loop)
            while not flag.is_set() and not shutting_down.is_set():
                try:
                    future.result(timeout=.2)
                    return True
                except concurrent.futures.TimeoutError: continue
                except Exception: return False
            future.cancel()
            return False

        def generate():
            iterator=None
            try:
                if flag.is_set() or shutting_down.is_set(): return
                iterator=engine.generate(text,voice,options)
                for samples,sample_rate,_ in iterator:
                    if flag.is_set() or shutting_down.is_set(): break
                    if sample_rate!=24000: raise ValueError('unsupported_sample_rate')
                    samples=np.asarray(samples,dtype=np.float32).reshape(-1)
                    if not np.isfinite(samples).all(): raise ValueError('invalid_samples')
                    pcm=(np.clip(samples,-1,1)*32767).astype('<i2').tobytes()
                    if pcm and not emit('audio',pcm): break
                if not flag.is_set(): emit('done')
            except Exception:
                # No registrar texto, referencias ni excepciones del modelo.
                emit('error')
            finally:
                if iterator is not None and hasattr(iterator,'close'):
                    try: iterator.close()
                    except Exception: pass
                with jobs_lock: cancel_flags.pop(identifier,None)

        with jobs_lock:
            if len(cancel_flags)+len(design_jobs)>=5: raise HTTPException(429,'Cola de síntesis llena')
            cancel_flags[identifier]=flag
            generation_pool.submit(generate)

        async def chunks():
            try:
                while True:
                    kind,data=await asyncio.wait_for(queue.get(),180)
                    if await request.is_disconnected(): break
                    if kind=='done': break
                    if kind=='error': raise RuntimeError('No se pudo completar la síntesis temporal')
                    yield data
            finally:
                flag.set()

        return StreamingResponse(chunks(),media_type='application/octet-stream',headers={
            'X-Audio-Format':'s16le','X-Audio-Sample-Rate':'24000','X-Audio-Channels':'1',
            'Cache-Control':'no-store','X-Accel-Buffering':'no'})
