"""Per-phase sampled process resident memory, not Python-only allocation tracing."""
import os
import time
import threading
from functools import wraps

if os.name=='nt':
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD),('faults',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ['peak_ws','working_set','peak_paged','paged','peak_nonpaged','nonpaged','pagefile','peak_pagefile']]
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetCurrentProcess.restype=wintypes.HANDLE
    kernel.K32GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
    def rss_bytes():
        c=Counters();c.cb=ctypes.sizeof(c)
        if not kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(),ctypes.byref(c),c.cb):raise OSError(ctypes.get_last_error())
        return int(c.working_set)
else:
    def rss_bytes():
        with open('/proc/self/statm') as f:return int(f.read().split()[1])*os.sysconf('SC_PAGE_SIZE')

class ResourceMeter:
    def __init__(self,interval=.05):self.interval=interval
    def __enter__(self):
        self.start_rss=rss_bytes();self.peak=self.start_rss;self.samples=1;self.stop=threading.Event();self.started=time.perf_counter();self.cpu=time.process_time()
        def sample():
            while not self.stop.wait(self.interval):
                self.peak=max(self.peak,rss_bytes());self.samples+=1
        self.thread=threading.Thread(target=sample,daemon=True);self.thread.start();return self
    def __exit__(self,*args):
        self.stop.set();self.thread.join();self.end_rss=rss_bytes();self.peak=max(self.peak,self.end_rss)
        self.result=dict(wall_s=time.perf_counter()-self.started,cpu_s=time.process_time()-self.cpu,rss_start_bytes=self.start_rss,rss_end_bytes=self.end_rss,rss_peak_sampled_bytes=self.peak,rss_peak_increment_bytes=max(0,self.peak-self.start_rss),sample_interval_s=self.interval,samples=self.samples+1,scope='whole process including loaded fields; sampled peak is a lower bound; increment is allocator-dependent')

def measured(fn):
    @wraps(fn)
    def wrapped(*args,**kwargs):
        with ResourceMeter() as meter:result=fn(*args,**kwargs)
        result['resources']=meter.result
        return result
    return wrapped
