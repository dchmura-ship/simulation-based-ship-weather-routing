"""Transactional completed tasks; unfinished work kept in append-only journals."""
import sqlite3,time,os,json,threading,datetime,ctypes
from pathlib import Path
from zoneinfo import ZoneInfo
from common import atomic,dumps,digest

class Store:
    def __init__(self,path,fingerprint):
        path=Path(path);path.mkdir(parents=True,exist_ok=True);self.path=path
        self.db=sqlite3.connect(path/'checkpoints.sqlite');self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY,value TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS tasks (key TEXT PRIMARY KEY,phase TEXT,payload TEXT,hash TEXT,calls INTEGER,seconds REAL,cpu REAL)')
        old=self.db.execute("SELECT value FROM meta WHERE key='fingerprint'").fetchone()
        if old and old[0]!=fingerprint:
            self.db.close();raise RuntimeError('Zmiana kodu/danych/konfiguracji: wznowienie zabronione. Uzyj nowego katalogu run.')
        self.db.execute("INSERT OR IGNORE INTO meta VALUES ('fingerprint',?)",(fingerprint,));self.db.commit()
        if self.db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise RuntimeError('checkpoint integrity')
        self.totals={p:{'tasks':n,'calls':c,'seconds':s,'cpu_s':cpu} for p,n,c,s,cpu in self.db.execute('SELECT phase,COUNT(*),SUM(calls),SUM(seconds),SUM(cpu) FROM tasks GROUP BY phase')}
    def get(self,key):
        row=self.db.execute('SELECT payload,hash FROM tasks WHERE key=?',(key,)).fetchone()
        if not row:return None
        payload=json.loads(row[0])
        if digest(payload)!=row[1]:raise RuntimeError('task checksum '+key)
        return payload
    def put(self,key,phase,payload,calls,seconds,cpu):
        with self.db:self.db.execute('INSERT INTO tasks VALUES (?,?,?,?,?,?,?)',(key,phase,dumps(payload),digest(payload),calls,seconds,cpu))
        row=self.totals.setdefault(phase,{'tasks':0,'calls':0,'seconds':0,'cpu_s':0});row['tasks']+=1;row['calls']+=calls;row['seconds']+=seconds;row['cpu_s']+=cpu
    def rows(self,phase):
        for key,payload,h in self.db.execute('SELECT key,payload,hash FROM tasks WHERE phase=? ORDER BY key',(phase,)):
            obj=json.loads(payload)
            if digest(obj)!=h:raise RuntimeError('task checksum '+key)
            yield key,obj
    def summary(self):return {p:dict(v) for p,v in self.totals.items()}
    def close(self):self.db.close()

def rss_mib():
    if os.name!='nt':return None
    from ctypes import wintypes
    class PMC(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD),('PeakWorkingSetSize',ctypes.c_size_t),('WorkingSetSize',ctypes.c_size_t),('QuotaPeakPagedPoolUsage',ctypes.c_size_t),('QuotaPagedPoolUsage',ctypes.c_size_t),('QuotaPeakNonPagedPoolUsage',ctypes.c_size_t),('QuotaNonPagedPoolUsage',ctypes.c_size_t),('PagefileUsage',ctypes.c_size_t),('PeakPagefileUsage',ctypes.c_size_t)]
    p=PMC();p.cb=ctypes.sizeof(p)
    kernel=ctypes.windll.kernel32;kernel.GetCurrentProcess.restype=wintypes.HANDLE
    fn=ctypes.windll.psapi.GetProcessMemoryInfo;fn.argtypes=[wintypes.HANDLE,ctypes.c_void_p,wintypes.DWORD];fn.restype=wintypes.BOOL
    ok=fn(kernel.GetCurrentProcess(),ctypes.byref(p),p.cb)
    return p.WorkingSetSize/1048576 if ok else None

class Progress:
    def __init__(self,path,plan,baseline,interval=15):
        self.path=Path(path);self.plan=plan;self.baseline=baseline;self.interval=interval;self.start=time.time();self.session_cpu=time.process_time();self.stop=threading.Event();self.guard=threading.Lock();self.current={};self.summary={};self.inflight_calls=0
        old=json.loads((self.path/'progress.json').read_text()) if (self.path/'progress.json').exists() else {}
        self.first=old.get('first_epoch',self.start);self.previous=old.get('active_total_s',0);self.previous_cpu=old.get('cpu_total_s',0);self.peak=old.get('sampled_rss_peak_mib',0) or 0;self.lost_calls=old.get('lost_calls',0)
        self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()
    def update(self,summary,**current):
        with self.guard:self.summary=summary;self.current.update(current)
    def loop(self):
        while not self.stop.wait(self.interval):self.emit()
    def emit(self):
        with self.guard:
            elapsed=time.time()-self.start;left=0;done=sum(v['tasks'] for v in self.summary.values());total=sum(self.plan.values())
            for phase,count in self.plan.items():
                s=self.summary.get(phase,{});observed=s.get('seconds',0)/max(s.get('tasks',0),1)
                n=s.get('tasks',0);cost=(5*self.baseline.get(phase,1)+n*observed)/(5+n)
                left+=max(0,count-n)*cost
            left+=max(0,total-done)*self.baseline.get('_overhead_per_task',0)
            self.peak=max(self.peak,rss_mib() or 0)
            obj={'first_epoch':self.first,'phase':self.current,'completed_tasks':done,'remaining_tasks':max(0,total-done),'planned_tasks':total,'percent':100*done/max(total,1),'completed_simulator_calls':sum(v['calls'] for v in self.summary.values()),'inflight_calls':self.inflight_calls,'lost_calls':self.lost_calls,'session_s':elapsed,'active_total_s':self.previous+elapsed,'calendar_s':time.time()-self.first,'cpu_total_s':self.previous_cpu+time.process_time()-self.session_cpu,'sampled_rss_peak_mib':self.peak,'eta_remaining_s':left,'eta_range_s':[left*.5,left*2],'eta_warsaw':datetime.datetime.fromtimestamp(time.time()+left,ZoneInfo('Europe/Warsaw')).isoformat(timespec='minutes'),'costs':self.summary,'workers':getattr(self,'workers',1)}
            obj['actual_simulator_calls_recorded']=obj['completed_simulator_calls']+self.inflight_calls+self.lost_calls
            obj['lost_work_count_is_lower_bound']=True
            atomic(self.path/'progress.json',obj)
            # Rewrite atomically: a truncated last append cannot poison a future resume.
            history=self.path/'progress.jsonl';tmp=history.with_suffix('.tmp')
            # Bound atomic-rewrite cost during multi-day runs; archived segments
            # remain immutable, while the active segment is <= about 1 MiB.
            if history.exists() and history.stat().st_size>=1048576:
                archive=self.path/'progress_history';archive.mkdir(exist_ok=True)
                os.replace(history,archive/(str(time.time_ns()).zfill(20)+'.jsonl'))
            with open(tmp,'wb') as dst:
                if history.exists():
                    with open(history,'rb') as src:
                        import shutil;shutil.copyfileobj(src,dst)
                dst.write((dumps(obj)+'\n').encode());dst.flush();os.fsync(dst.fileno())
            os.replace(tmp,history)
            print(f"{obj['percent']:.1f}% | zadania {done}/{total}, pozostalo {max(0,total-done)} | {self.current}\n"
                  f"Symulacje {obj['actual_simulator_calls_recorded']} (przerwane {self.lost_calls}); sesja {elapsed/60:.1f} min; aktywny lacznie {obj['active_total_s']/3600:.2f} h; kalendarzowo {obj['calendar_s']/3600:.2f} h; workers={obj['workers']}\n"
                  f"ETA calosci {left/3600:.1f} h (zakres {left*.5/3600:.1f}-{left*2/3600:.1f} h), koniec Europe/Warsaw: {obj['eta_warsaw']}",flush=True)
    def close(self):self.stop.set();self.thread.join();self.emit()
