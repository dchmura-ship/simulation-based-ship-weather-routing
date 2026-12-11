"""Atomic per-job checkpoints, integrity-checked; interrupted jobs restart from their beginning."""
import time
from pathlib import Path
from .common import read_json,write_json,sha256

class Jobs:
    def __init__(self,out,identity):
        self.out=Path(out);self.identity=identity;self.index_path=self.out/'checkpoint_index.json'
        self.index=read_json(self.index_path) if self.index_path.exists() else {}
        self.active=self.out/'active_job.json'
        if self.active.exists():
            history_path=self.out/'interrupted_jobs.json';history=read_json(history_path) if history_path.exists() else []
            history.append(read_json(self.active));write_json(history_path,history);self.active.unlink()
    def heartbeat(self,started_calls,completed_calls):
        status=read_json(self.active);status.update(simulator_calls_started_lower_bound=int(started_calls),simulator_calls_completed_lower_bound=int(completed_calls),updated_epoch=time.time());write_json(self.active,status)
    def do(self,name,fn):
        path=self.out/name
        if name in self.index:
            meta=self.index[name]
            if meta['identity']!=self.identity or not path.exists() or sha256(path)!=meta['sha256']:raise ValueError('Invalid checkpoint: '+name)
            print(' REUSE',name,flush=True);return read_json(path)
        write_json(self.active,dict(job=name,started_epoch=time.time(),simulator_calls_started_lower_bound=0,simulator_calls_completed_lower_bound=0,note='Unclean shutdown can leave unrecorded calls. Interrupted work excluded from completed-study counts and logged separately.'))
        value=fn();write_json(path,value)
        self.index[name]=dict(identity=self.identity,sha256=sha256(path),completed_epoch=time.time())
        write_json(self.index_path,self.index);self.active.unlink();return value
