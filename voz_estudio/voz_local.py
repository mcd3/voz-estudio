from pathlib import Path
import tempfile, subprocess as sp, threading, shutil, os, json, re
from fastapi import Request, HTTPException, UploadFile

from .storage import DATA
root=Path(os.environ.get('VOZ_TINYASR_DIR', Path.home()/'TinyASR')).resolve()
seed=root/'SeedVC'
converter=Path(__file__).with_name('conversor.py').resolve()
python=seed/'.venv/Scripts/python.exe'
voices=DATA/'voices'
lock=threading.Lock()
window=None

def local(r):
    host=r.headers.get('host','')
    if (r.client.host not in ('127.0.0.1','::1') or host.split(':')[0] not in ('127.0.0.1','localhost')
        or r.headers.get('origin','http://'+host)!='http://'+host or r.headers.get('x-voz-local')!='1'):
        raise HTTPException(403,'Solo en este portátil.')

def catalog():
    found={}
    for p in voices.glob('*/reference.wav'):
        key=p.parent.name
        if not re.fullmatch('[a-f0-9]{32}',key) or p.resolve().parent.parent!=voices.resolve():continue
        try:
            item=json.loads(p.with_name('voice.json').read_text('utf-8-sig'))
            if item['status']=='ready' and item['id']==key:found[key]=item['name']
        except (ValueError,OSError,KeyError):continue
    return found

def options():
    env={k:v for k,v in os.environ.items() if not k.startswith(('PYTHON','VOZ_'))}
    env['PYTHONUTF8']='1'
    return dict(env=env,creationflags=sp.CREATE_NO_WINDOW,stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL)

def mount(app):
    @app.get('/api/local/voces')
    def lista(request:Request):
        local(request)
        return catalog()

    @app.post('/api/local/directo/{key}')
    def abrir(key:str,request:Request):
        global window
        local(request)
        if key not in catalog():raise HTTPException(404,'Voz no disponible.')
        if not python.is_file() or not (seed/'real-time-gui.py').is_file() or not converter.is_file():
            raise HTTPException(503,'Configura Seed-VC en VOZ_TINYASR_DIR.')
        with lock:
            if window and window.poll() is None:raise HTTPException(409,'Cambia la voz en el menú superior de la ventana abierta.')
            config=options()
            config['env'].update(VOZ_DIRECTO_VOCES=str(voices.resolve()),VOZ_DIRECTO_SEED=str(seed.resolve()))
            window=sp.Popen([str(python),str(converter),'--realtek',key],cwd=seed,**config)
        return {'ok':True}

    @app.post('/api/local/texto')
    def texto(request:Request,audio:UploadFile):
        local(request)
        if audio.size and audio.size>524288000:raise HTTPException(413,'Máximo 500 MB.')
        if not python.is_file() or not (root/'transcribir.py').is_file():
            raise HTTPException(503,'Configura TinyASR en VOZ_TINYASR_DIR.')
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'nota.wav'
            with src.open('wb') as f:shutil.copyfileobj(audio.file,f)
            try:
                sp.run([str(python),'transcribir.py',str(src)],cwd=root,timeout=3600,check=True,**options())
            except (sp.SubprocessError,OSError):
                raise HTTPException(422,'No se pudo leer el audio con TinyASR.')
            return {'texto':Path(str(src)+'.tinyasr.txt').read_text('utf8').strip()}
