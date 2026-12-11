"""Deterministic identifiers, atomic persistence and process lock."""
import hashlib, json, os, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent

def clean(x):
    if isinstance(x, dict): return {str(k):clean(v) for k,v in x.items()}
    if isinstance(x, (list,tuple)): return [clean(v) for v in x]
    if isinstance(x, np.ndarray): return clean(x.tolist())
    if isinstance(x, np.generic): return clean(x.item())
    if isinstance(x, float) and not np.isfinite(x): return None
    if isinstance(x, Path): return str(x)
    return x

def dumps(x): return json.dumps(clean(x),ensure_ascii=False,sort_keys=True,allow_nan=False)
def digest(x): return hashlib.sha256(dumps(x).encode()).hexdigest()
def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''): h.update(b)
    return h.hexdigest()
def atomic(path,obj):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    with open(tmp,'w',encoding='utf8') as f:
        f.write(dumps(obj)); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)
def read(path): return json.loads(Path(path).read_text(encoding='utf8'))
def validate_config(c):
    if not 1<=c['execution']['workers']<=max(1,os.cpu_count() or 1):raise ValueError('Invalid worker count')
    if c['simulation']['dt_s']<=0 or c['simulation']['hold_s']<=0:raise ValueError('Positive time steps required')
    if any(b<2*c['optimization']['population'] for b in c['optimization']['budget_candidates']+[c['optimization']['budget'],c['pilot']['budget']]):raise ValueError('Budget must cover seed and initial population')
    if len(set(c['optimization']['restarts']))!=len(c['optimization']['restarts']):raise ValueError('Duplicate restarts')
    if any(len(w)!=3 or min(w)<0 or abs(sum(w)-1)>1e-10 for w in c['analysis']['weights'].values()):raise ValueError('Invalid preference weights')
    if len(c['analysis']['normalization'])!=3 or min(c['analysis']['normalization'])<=0:raise ValueError('Invalid normalization')
    if c['monte_carlo']['levels']['zero']!=[0,0,0]:raise ValueError('Zero level must have no perturbation')
def rng(namespace,*keys):
    seed=int.from_bytes(hashlib.sha256(dumps([namespace,*keys]).encode()).digest()[:16],'little')
    return np.random.default_rng(seed)

class Lock:
    """OS byte lock automatically released on crash; the file itself is not a lock."""
    def __init__(self,path): self.path=Path(path)
    def __enter__(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.f=open(self.path,'a+b'); self.f.seek(0)
        if self.path.stat().st_size==0: self.f.write(b'0'); self.f.flush()
        self.f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(self.f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            self.f.close(); raise RuntimeError('Drugie uruchomienie jest zablokowane.')
        return self
    def __exit__(self,*args): self.f.close()

def source_fingerprint(config):
    import importlib,sys
    paths=list(ROOT.glob('*.py'))+list(ROOT.glob('*.json'))+list(ROOT.glob('*.cmd'))+list(ROOT.glob('*.ps1'))+list(ROOT.glob('requirements*.txt'))
    paths=[p for p in paths if p.name not in ['MANIFEST.json','readiness.json']]
    paths += [Path(p) for p in config['data'].values() if isinstance(p,str) and Path(p).is_file()]
    paths += sorted((ROOT/'prepared').glob('*'))
    paths += [p for p in (ROOT/'vendor').rglob('*') if p.is_file() and p.suffix.lower() in ['.dll','.pyd']]
    paths += sorted(Path(config['data']['ais_dir']).glob('*.zip'))
    files={str(p.resolve()):sha(p) for p in paths if p.is_file()}
    runtime={'python':sys.version,'packages':{name:getattr(importlib.import_module(name),'__version__','unknown') for name in ['numpy','pandas','xarray','h5py','h5netcdf','matplotlib','scipy','numba','llvmlite']}}
    return {'files':files,'runtime':runtime,'fingerprint':digest({'files':files,'runtime':runtime})}
