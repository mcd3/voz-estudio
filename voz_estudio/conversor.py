import sys, os, json, re
from pathlib import Path
import time,threading,queue
import numpy as np
import soundfile as sf
import soxr
import motor_directo as engine
from motor_directo import B,SR,Session
voices=Path(os.environ['VOZ_DIRECTO_VOCES'])
seed_dir=Path(os.environ['VOZ_DIRECTO_SEED'])
os.chdir(seed_dir)
sys.path.insert(0,str(seed_dir))

class Banco:
    def __init__(self):
        self.items={}
        self.cache={}
        for p in voices.glob('*/reference.wav'):
            k=p.parent.name
            if not re.fullmatch('[a-f0-9]{32}',k) or p.resolve().parent.parent!=voices.resolve():continue
            try:
                meta=json.loads(p.with_name('voice.json').read_text('utf-8-sig'))
                if meta['status']=='ready' and meta['id']==k:
                    self.items[k]=(meta['name']+' · '+k[:6],p)
            except (ValueError,OSError,KeyError):continue

    def prepare(self,initial):
        self.model,_=engine.load(self.items[initial][1])
        probe=(.05*np.sin(np.arange(B)*.035)).astype('float32')
        for k,(_,path) in self.items.items():
            try:
                x,r=sf.read(path,dtype='float32',always_2d=True)
                ref=soxr.resample(x.mean(axis=1),r,22050)
                engine.REF=path
                core=engine.seed
                core.prompt_condition=None
                Session((self.model,ref)).block(probe)
                if core.reference_wav_name!=str(path) or core.prompt_condition is None:raise ValueError(k)
                self.cache[k]=(ref,core.prompt_condition,core.mel2,core.style2)
            except Exception:
                if k==initial:raise
                print('Referencia omitida',k[:6],flush=True)
        self.activate(initial)

    def activate(self,k):
        core=engine.seed
        engine.REF=self.items[k][1]
        ref,core.prompt_condition,core.mel2,core.style2=self.cache[k]
        core.reference_wav_name=str(engine.REF)
        self.current=k
        return ref

    def session(self,k):
        return Session((self.model,self.activate(k)))

    def block(self,session,k,x):
        if self.current!=k:
            session.ref=self.activate(k)
        return session.block(x)

def check():
    bank=Banco()
    keys=list(bank.items)
    bank.prepare(keys[0])
    session=bank.session(keys[0])
    x,r=sf.read(sys.argv[sys.argv.index('--check')+1],dtype='float32',always_2d=True)
    x=soxr.resample(x.mean(axis=1),r,SR)
    start=int(np.argmax(abs(x[:len(x)-B])))
    probe=x[start:start+B]
    for _ in range(4):session.block(probe)
    times=[]
    for k in keys+[keys[0]]:
        t=time.perf_counter()
        y=bank.block(session,k,probe)
        times.append(round(1000*(time.perf_counter()-t)))
        assert np.isfinite(y).all() and np.max(abs(y))>.001 and engine.seed.reference_wav_name==str(bank.items[k][1])
    print('Voces',len(keys),'ms por bloque',times,flush=True)

def ui():
    bank=Banco()
    key=sys.argv[sys.argv.index('--voz')+1]
    title=bank.items[key][0]
    requested=[key]
    import tkinter as tk
    from tkinter import ttk
    import sounddevice as sd
    root=tk.Tk();root.title('Seed-VC · '+title);root.geometry('720x685')
    panel=ttk.Frame(root,padding=24);panel.pack(fill='both',expand=True)
    ttk.Label(panel,text='Cambiar voz en directo',font=('Segoe UI',18,'bold')).pack(anchor='w')
    ttk.Label(panel,text='Teams · Micrófono Stream Mix (Elgato Virtual Audio) · Altavoz de tu elección').pack(anchor='w',pady=8)
    selector=ttk.Combobox(panel,state='disabled')
    selector.pack(fill='x',pady=6)
    selector.set(title)
    def change(event):
        requested[0]=next(k for k in bank.cache if bank.items[k][0]==selector.get())
        root.title('Seed-VC · '+selector.get())
    selector.bind('<<ComboboxSelected>>',change)
    devs=sd.query_devices()
    def select(label,typ):
        ttk.Label(panel,text=label).pack(anchor='w',pady=(10,3))
        choices={f"{i} · {d['name']}  ({sd.query_hostapis(d['hostapi'])['name']})":i for i,d in enumerate(devs) if not any(x in d['name'].lower() for x in ('mezcla estéreo','stereo mix')) and d['max_'+typ+'_channels'] and sd.query_hostapis(d['hostapi'])['name'] in ('MME','Windows WASAPI','Windows DirectSound')}
        c=ttk.Combobox(panel,state='readonly',values=list(choices));c.pack(fill='x')
        # Only suggest a physical capture endpoint. Never fall back to speakers.
        if typ=='input':
            for label,idx in choices.items():
                name=label.lower()
                if 'wasapi' in name and not any(w in name for w in ('wave link','wavelink','virtual','mezcla','cable','loopback')):
                    if any(w in name for w in ('microphone','micrófono','mic ')):
                        c.set(label)
                        break
        else:
            for label,idx in choices.items():
                if 'wasapi' in label.lower() and devs[idx]['name'].lower()=='system (elgato virtual audio)':
                    c.set(label)
                    break
        return lambda:choices.get(c.get())
    mic=select('Entrada · elige el micrófono con el que hablas','input')
    phones=select('Salida · elige un canal virtual de Wave Link para Teams','output')
    tone=tk.IntVar(value=6)
    tk.Scale(panel,variable=tone,from_=3,to=12,orient='horizontal',label='Pasos de difusión · más pasos requieren más tiempo').pack(fill='x',pady=7)
    bypass=tk.BooleanVar(value=False)
    ttk.Checkbutton(panel,text='Comparar: escuchar solo mi micrófono, sin Seed-VC',variable=bypass).pack(anchor='w',pady=6)
    status=ttk.Label(panel,text='Preparando voz…',wraplength=550);status.pack(anchor='w',pady=8)
    events=queue.Queue();stop=threading.Event();state=[None,0,False]
    def prepare():
        try:
            bank.prepare(key)
            events.put(('ready',f'{len(bank.cache)} voces listas. Pulsa Iniciar y cambia de voz en el menú superior.'))
        except Exception as e:
            import traceback; traceback.print_exc();events.put(('error',str(e)))
    def audio_api(idx):
        return sd.query_hostapis(devs[idx]['hostapi'])['name']
    def choices(idx,kind):
        import re
        def name(d):
            return re.sub(r'[^a-z0-9]','',d['name'].lower())
        original=name(devs[idx])
        found=[idx]
        for api in ('Windows WASAPI','Windows DirectSound','MME'):
            matches=[j for j,d in enumerate(devs) if d['max_'+kind+'_channels'] and audio_api(j)==api and name(d)==original]
            if len(matches)==1 and matches[0]!=idx:found.append(matches[0])
        return found
    def run(i,o):
        import soxr
        from contextlib import ExitStack
        blocks=queue.Queue(maxsize=3)
        output=queue.Queue(maxsize=4)
        metrics=[0,0,0]
        chunk=np.empty(0,dtype=np.float32)
        active=False
        def play(data,n,when,status):
            nonlocal chunk,active
            data.fill(0)
            if stop.is_set():return
            if status.output_underflow:metrics[1]+=1
            if not active:
                if output.qsize()<2:return
                active=True
            pos=0
            while pos<n:
                if not len(chunk):
                    try:chunk=output.get_nowait()
                    except queue.Empty:
                        active=False;metrics[1]+=1;break
                k=min(len(chunk),n-pos)
                data[pos:pos+k]=chunk[:k,None]
                chunk=chunk[k:]
                pos+=k
        def capture(data,n,when,status):
            if status.input_overflow:metrics[0]+=1
            if blocks.full():
                metrics[2]+=1
                try:blocks.get_nowait()
                except queue.Empty:pass
            blocks.put_nowait(data.copy())
        def open_device(idx,kind):
            last=''
            for j in choices(idx,kind):
                if stop.is_set():raise RuntimeError('Detenido')
                d=devs[j]
                rate=int(d['default_samplerate'])
                channels=min(2,d['max_'+kind+'_channels'])
                stream=None
                try:
                    kwargs=dict(device=j,samplerate=rate,channels=channels,dtype='float32',latency='low')
                    if kind=='input':
                        stream=sd.InputStream(**kwargs,blocksize=round(rate*B/SR),callback=capture)
                    else:
                        stream=sd.OutputStream(**kwargs,callback=play)
                    stack.callback(stream.close)
                    stream.start()
                    return stream,rate,channels,j
                except sd.PortAudioError as e:
                    if stream is not None:stream.close()
                    last=str(e)
                    print(kind,j,audio_api(j),last,flush=True)
            raise RuntimeError(('Micrófono' if kind=='input' else 'Salida')+': '+last[:100]+'. Reconecta los cascos y vuelve a abrir el conversor.')
        try:
            with ExitStack() as stack:
                out,ro,no,oid=open_device(o,'output')
                inp,ri,ni,iid=open_device(i,'input')
                print('Dispositivos activos',iid,oid,flush=True)
                session=bank.session(requested[0])
                while not stop.is_set():
                    try:x=blocks.get(timeout=1.5)
                    except queue.Empty:raise RuntimeError('No llegan datos del micrófono. Reinicia el conversor.')
                    x=x[:,int(np.argmax(np.mean(x*x,axis=0)))].copy()
                    if ri!=SR:x=soxr.resample(x,ri,SR)
                    start=time.perf_counter()
                    session.steps=state[1] or 6
                    y=x if state[2] else bank.block(session,requested[0],x)
                    ms=(time.perf_counter()-start)*1000
                    if ro!=SR:y=soxr.resample(y,SR,ro)
                    if stop.is_set():break
                    try:output.put(y,timeout=0.6)
                    except queue.Full:raise RuntimeError('La salida no consume audio. Comprueba los auriculares.')
                    events.put(('live',f'{"Micro original" if state[2] else bank.items[bank.current][0]} · cortes {sum(metrics)} · {iid} → {oid} · proceso {ms:.0f} ms · entrada {20*np.log10(1e-6+np.max(np.abs(x))):.0f} dB'))
                out.abort()
                print('Desbordamientos de entrada, cortes de salida, descartes:',metrics,flush=True)
            events.put(('ready','Detenido.'))
        except Exception as e:events.put(('ready','Error de audio: '+str(e)))
    def start():
        if mic() is None or phones() is None:status.config(text='Selecciona entrada y salida.');return
        if 'elgato virtual audio' in devs[phones()]['name'].lower():
            if 'elgato virtual audio' in devs[mic()]['name'].lower():
                status.config(text='Elige un micrófono físico para evitar un bucle.');return
            if not any(d['name'].lower()=='stream mix (elgato virtual audio)' and d['max_input_channels'] for d in devs):
                status.config(text='Abre Wave Link y comprueba Stream Mix.');return
        button.config(state='disabled');stop.clear()
        threading.Thread(target=run,args=(mic(),phones()),daemon=True).start()
    button=ttk.Button(panel,text='Iniciar',state='disabled',command=start);button.pack(side='left',expand=True,fill='x')
    ttk.Button(panel,text='Detener (Esc)',command=stop.set).pack(side='left',expand=True,fill='x')
    def tick():
        state[1]=tone.get();state[2]=bypass.get()
        while not events.empty():
            k,s=events.get();status.config(text=s)
            if k=='ready':
                selector.configure(values=sorted(bank.items[i][0] for i in bank.cache),state='readonly')
                button.config(state='normal')
        root.after(60,tick)
    root.bind('<Escape>',lambda e:stop.set())
    root.protocol('WM_DELETE_WINDOW',lambda:(stop.set(),root.destroy()))
    threading.Thread(target=prepare,daemon=True).start();tick();root.mainloop()
if __name__=='__main__':
    check() if '--check' in sys.argv else ui()
