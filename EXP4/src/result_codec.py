"""Lossless numeric storage and deterministic replay of non-front controls.

Every objective, constraint, metric and convergence checkpoint is stored.
Controls needed by reporting are stored explicitly. Remaining controls are
represented by the exact algorithm/seed plus recorded evaluations; materialize()
reconstructs them without running the trajectory simulator.
"""
import base64,zlib,copy
import numpy as np

def pack_array(array):
    a=np.asarray(array,dtype='<f8')
    return {'shape':list(a.shape),'f64_zlib_base64':base64.b64encode(zlib.compress(a.tobytes(),1)).decode('ascii')}
def unpack_array(value):
    return np.frombuffer(zlib.decompress(base64.b64decode(value['f64_zlib_base64'])),dtype='<f8').reshape(value['shape'])

def encode(result):
    r=dict(result); X=result['X']; indices=sorted(set(result['front_indices'])|{int(np.argmin(np.array(result['G']).ravel()))})
    r['storage_format']='exp4_exact_replay_v1'
    r['X']={'indices':indices,'selected':pack_array([X[i] for i in indices]),'total_candidates':len(X),'representation':'selected controls plus exact deterministic replay from recorded F/G'}
    r['F']=pack_array(result['F']); r['G']=pack_array(result['G'])
    columns=[k for k in result['metrics'][0] if k not in ['reason','feasible']]
    if any(k=='trajectory' for k in columns): raise ValueError('Compact worker results must not contain traced trajectories')
    rows=result['metrics']; r['metrics']={'columns':columns,'numeric':pack_array([[np.nan if row[k] is None else row[k] for k in columns] for row in rows]),'feasible':[r['feasible'] for r in rows],'reason':[r['reason'] for r in rows]}
    return r

class ControlArchive(dict):
    def __init__(self,indices,values,count,record):
        super().__init__(zip(indices,values)); self.total_candidates=count; self.record=record; self._all=None
    def __len__(self): return self.total_candidates
    def __getitem__(self,index):
        if dict.__contains__(self,index): return dict.__getitem__(self,index)
        return self.materialize()[index]
    def materialize(self):
        if self._all is None: self._all=replay_controls(self.record,self)
        return self._all

def decode(record):
    if record.get('storage_format')!='exp4_exact_replay_v1': return record
    r=dict(record); r['F']=unpack_array(r['F']).tolist(); r['G']=unpack_array(r['G']).tolist()
    data=r['metrics']; rows=[]
    for values,feasible,reason in zip(unpack_array(data['numeric']),data['feasible'],data['reason']):
        row={k:None if np.isnan(v) else float(v) for k,v in zip(data['columns'],values)}
        row.update(feasible=feasible,reason=reason); rows.append(row)
    r['metrics']=rows; x=r['X']; r['X']=ControlArchive(x['indices'],unpack_array(x['selected']).tolist(),x['total_candidates'],r)
    return r

def replay_controls(record,stored):
    import json
    from common import ROOT
    from experiment import identity
    from simulator import Simulator
    from algorithms import run
    c=copy.deepcopy(record['configuration']); manifest=json.loads((ROOT/'data/manifest.json').read_text())
    if identity(c,manifest)!=record['run_hash']: raise RuntimeError('Exact replay requires the recorded code, dependencies, configuration and manifest')
    task=record['task']; local=copy.deepcopy(c)
    for k,v in task['extra'].items():
        if k in local['simulation']: local['simulation'][k]=v
    class ReplaySimulator(Simulator):
        def evaluate(self,X,trace=False):
            if trace: raise ValueError('Replay uses recorded evaluations; it does not simulate trajectories')
            start=self.calls; end=start+len(X)
            if end>record['evaluations']: raise RuntimeError('Replay exceeded the recorded evaluation count')
            for i in range(start,end):
                if dict.__contains__(stored,i):
                    np.testing.assert_array_equal(X[i-start],dict.__getitem__(stored,i))
            self.calls=end
            return np.asarray(record['F'][start:end]),np.asarray(record['G'][start:end]),record['metrics'][start:end]
    sim=ReplaySimulator(local,task['case'],task['scenario'])
    result=run(sim,task['method'],task['D'],task['budget'],task['population'],task['seed'],local,task['extra'].get('elite_ratio'))
    if result['F']!=record['F'] or result['G']!=record['G']: raise RuntimeError('Replay mismatch')
    return result['X']
