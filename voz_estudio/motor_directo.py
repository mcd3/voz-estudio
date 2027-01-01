import os, importlib.util, types
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='3',PYTHONUTF8='1')
import numpy as np
import soundfile as sf
import soxr
REF=None
SR=48000
B=17280
def load(reference):
    global REF
    REF=reference
    import torch
    global seed
    torch.set_num_threads(3)
    spec=importlib.util.spec_from_file_location('seed','real-time-gui.py')
    seed=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    seed.device=torch.device('cuda:0')
    torch.cuda.set_device(0)
    seed.print=lambda *a,**k:None
    seed.load_custom_model_from_hf=lambda repo,name,*args,**kw:{'campplus_cn_common.bin':'campplus_cn_common.bin','hift.pt':'weights/hift.pt'}[name]
    model=seed.load_models(types.SimpleNamespace(fp16=True,checkpoint_path='weights/seed.pth',config_path='weights/local.yml'))
    import modules.flow_matching as flow
    flow.tqdm=lambda seq:seq
    ref,r=sf.read(REF,dtype='float32',always_2d=True)
    ref=ref.mean(axis=1)
    return model,soxr.resample(ref,r,22050)
class Session:
    def __init__(self,vc,steps=6):
        import torch
        torch.manual_seed(42)
        self.model,self.ref=vc
        self.steps=steps
        self.head,self.tail,self.ret=130,12,B//960+4
        self.buf=np.zeros((self.head+self.tail+self.ret)*320,np.float32)
        self.fade=np.sin(np.linspace(0,np.pi/2,2880,dtype=np.float32))**2
        self.last=np.zeros_like(self.fade)
    def block(self,x):
        import torch
        a=soxr.resample(x,SR,16000)
        self.buf[:-len(a)]=self.buf[len(a):]
        self.buf[-len(a):]=a
        if np.max(abs(self.buf[-(self.ret+self.tail)*320:]))<.004:
            self.last.fill(0)
            return np.zeros(B,np.float32)
        y=seed.custom_infer(self.model,self.ref,str(REF),torch.from_numpy(self.buf).to(seed.device),len(a),self.head,self.tail,self.ret,self.steps,0.0,6.0,1.6)
        z=soxr.resample(y.float().cpu().numpy(),22050,SR)
        if not np.isfinite(z).all():raise RuntimeError('Audio inválido')
        k=len(self.last)
        front=z[:k+960]
        corr=np.correlate(front,self.last,'valid')
        power=np.cumsum(np.r_[0.,front.astype(float)**2])
        pos=np.argmax(corr/np.sqrt(1e-8+power[k:]-power[:-k]))
        z=z[pos:]
        z[:k]=z[:k]*self.fade+self.last*(1-self.fade)
        self.last=z[B:B+k].copy()
        return np.clip(z[:B],-.97,.97)
