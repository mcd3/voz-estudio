import re, subprocess, shutil, tempfile
from pathlib import Path
import av

def trim(path, duration):
    ff = shutil.which("ffmpeg")
    if not ff or duration < 1:
        return duration
    def run(*args):
        return subprocess.run([ff,"-nostdin","-hide_banner","-nostats",*args],stderr=subprocess.PIPE,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).stderr.decode(errors="replace")
    log=run("-i",str(path),"-af","silencedetect=n=-55dB:d=0.8","-f","null","-")
    spans=re.findall(r"silence_start: ([\d.]+).*?silence_end: ([\d.]+)",log,re.S)
    if not spans:
        return duration
    start,end=0,None
    if float(spans[0][0])<0.05:
        start=max(0,float(spans[0][1])-0.24)
    if float(spans[-1][1])>=duration-0.02:
        end=float(spans[-1][0])+0.32
    if (not start and not end) or (end or duration)-start<0.5:
        return duration
    import uuid
    dst=path.with_name(uuid.uuid4().hex+'.tmp.mp3')
    try:
        args=['-ss',str(start)]
        if end:
            args+=['-to',str(end)]
        run('-v','error','-i',str(path),*args,'-c:a','copy',str(dst))
        with av.open(str(dst)) as audio:
            seconds=sum(frame.samples/frame.sample_rate for frame in audio.decode(audio=0))
        if not 0.4<seconds<duration-0.25 or abs(seconds-((end or duration)-start))>0.15:
            return duration
        import time
        for attempt in range(12):
            try:
                dst.replace(path)
                break
            except PermissionError:
                if attempt==11:raise
                time.sleep(0.05*(attempt+1))
        return seconds
    finally:
        dst.unlink(missing_ok=True)
