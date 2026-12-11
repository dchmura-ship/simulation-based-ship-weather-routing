import os,json,hashlib,time,ctypes
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def digest(obj): return hashlib.sha256(json.dumps(obj,sort_keys=True,default=str).encode()).hexdigest()
def atomic_json(path,obj):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('w',encoding='utf8') as f:
        json.dump(obj,f,indent=2,default=lambda x:x.tolist() if hasattr(x,'tolist') else str(x),allow_nan=False); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)
def config(path=None): return json.loads(Path(path or ROOT/'config.json').read_text(encoding='utf8'))
def peak_ram_mb():
    if os.name!='nt': return None
    from ctypes import wintypes
    class PMC(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ['PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage']]
    p=PMC(); p.cb=ctypes.sizeof(p)
    handle=ctypes.windll.kernel32.GetCurrentProcess
    handle.restype=wintypes.HANDLE
    query=ctypes.windll.psapi.GetProcessMemoryInfo
    query.argtypes=[wintypes.HANDLE,ctypes.POINTER(PMC),wintypes.DWORD]
    query.restype=wintypes.BOOL
    if not query(handle(),ctypes.byref(p),p.cb): raise ctypes.WinError()
    return p.PeakWorkingSetSize/2**20

