import ctypes as c
import json, threading, time, uuid
from pathlib import Path
from fastapi import Request, HTTPException
from starlette.concurrency import run_in_threadpool

from .storage import DATA
from .voz_local import root as local_root
root = local_root / 'motor'
folder = DATA / 'Transcripciones'
lock = threading.Lock()
session = models = None
key = ""
last = 0

import wave
import numpy as np
recorder = None

def process(token, audio, finish, record=False):
    global recorder, track, part
    global session, models, key, last, lib, committed, partial, output, offset, tail
    with lock:
        err = c.create_string_buffer(512)
        P,S,N = c.c_void_p,c.c_char_p,c.c_size_t
        if not models:
            lib = c.CDLL(str(root/'target/release/tinyasr.dll'))
            def bind(name, result, *args):
                f = getattr(lib,'tinyasr_'+name)
                f.restype, f.argtypes = result,args
            bind('load_file',P,S,S,P,N)
            bind('session_new',P,P,S,P,c.c_uint32,c.c_int,P,N)
            bind('session_push',S,P,S,N)
            bind('session_finish',S,P)
            bind('session_free',None,P)
            models = lib.tinyasr_load_file(*(str(root/'models'/x).encode() for x in ('en-es-it-pt.tzf','silero_vad.onnx')),err,512)
            if not models:
                raise HTTPException(503,'Modelo no disponible')
        now = time.monotonic()
        if not token:
            if session:
                if now-last < 12:
                    raise HTTPException(409,'Hay otro dictado activo')
                lib.tinyasr_session_free(session)
                session = None
            if recorder:
                recorder.close()
                recorder = None
            folder.mkdir(parents=True,exist_ok=True)
            output = folder / (time.strftime('Dictado-%Y-%m-%d_%H-%M-%S-') + uuid.uuid4().hex[:8] + '.txt')
            output.touch(exist_ok=False)
            offset, tail = 0, ''
            session = lib.tinyasr_session_new(models,b'es',None,4,0,err,512)
            if not session:
                raise HTTPException(503,'No se pudo iniciar TinyASR')
            key, committed, partial = uuid.uuid4().hex, [], []
            track, part = record, 0
        if token and (token != key or not session):
            raise HTTPException(409,'Dictado caducado')
        last = now
        try:
            if track and audio:
                if not recorder or recorder.getnframes() >= 16000*3600:
                    if recorder:
                        recorder.close()
                    part += 1
                    recorder = wave.open(str(output.with_suffix(f'.micro-{part:03}.wav')), 'wb')
                    recorder.setparams((1,2,16000,0,'NONE','NONE'))
                samples = np.frombuffer(audio,dtype='<f4')
                recorder.writeframes((np.clip(samples,-1,1)*32767).astype('<i2').tobytes())
            raw = lib.tinyasr_session_finish(session) if finish else lib.tinyasr_session_push(session,audio,len(audio)//4)
            for e in json.loads(raw or b'[]'):
                if e['type']=='commit':
                    committed.extend(e['words'])
                    partial=[]
                elif e['type']=='partial':
                    partial=e['open']+e['tail']
                elif e['type']=='replace':
                    committed=e['words']
            # Only the unconfirmed suffix can change. TinyPar is disabled.
            fixed = ' '.join(w['text'] for w in committed)
            pending = '' if finish else ' '.join(w['text'] for w in partial)
            if fixed or pending != tail or finish:
                prefix = ((' ' if offset else '') + fixed).encode() if fixed else b''
                suffix = ((' ' if offset or fixed else '') + pending).encode() if pending else b''
                with output.open('r+b') as out:
                    out.seek(offset)
                    out.write(prefix + suffix)
                    out.truncate()
                offset += len(prefix)
                tail = pending
                committed.clear()
            return dict(token=key, confirmed=fixed, pending=pending, filename=output.name)
        finally:
            if finish:
                lib.tinyasr_session_free(session)
                session, committed, partial = None, [], []
                if recorder:
                    recorder.close()
                    recorder = None

def mount(app):
    @app.post('/api/dictar')
    async def dictar(request: Request, token: str='', finish: bool=False, record: bool=False):
        host=request.headers.get('host','')
        if (request.client.host not in ('127.0.0.1','::1') or host.split(':')[0] not in ('localhost','127.0.0.1')
            or request.headers.get('origin')!='http://'+host or request.headers.get('content-type')!='application/octet-stream'):
            raise HTTPException(403)
        if not request.headers.get('content-length','').isdigit() or int(request.headers['content-length'])>64000:
            raise HTTPException(413)
        if not (root/'target/release/tinyasr.dll').is_file():
            raise HTTPException(503,'Configura VOZ_TINYASR_DIR para dictar.')
        audio=await request.body()
        if len(audio)%4 or (finish and not token):
            raise HTTPException(400)
        return await run_in_threadpool(process,token,audio,finish,record)
