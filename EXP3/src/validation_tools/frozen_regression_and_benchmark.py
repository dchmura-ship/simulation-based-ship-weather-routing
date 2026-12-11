import sqlite3,json,time,copy
import numpy as np
from common import ROOT,read,atomic,digest
from environment import Environment,Perturbation
from model import simulate,warm_engine
c=read(ROOT/'config.json');env=Environment(c);cases=read(ROOT/'prepared/design_cases.json')
warm_engine(cases[0],env,c)
old=ROOT.parent/'exp3_controlspace_v2/runs/pilot_20261120T111824Z/checkpoints.sqlite'
db=sqlite3.connect('file:'+str(old)+'?mode=ro',uri=True);rows=[];bench=[]
for key,payload in db.execute("select key,payload from tasks where phase='optimization'"):
 o=json.loads(payload);caseid=key.split('/')[1];method=key.split('/')[-1];case=next(x for x in cases if x['case_id']==caseid)
 for idx in sorted(set(o['representatives'].values())):
  u=o['controls'][idx];out={}
  for dt in [30,15,7.5]:
   start=time.perf_counter();r,_=simulate(u,case,env,c,dt=dt);out[str(dt)]=r[0]
   print(caseid,method,idx,dt,r[0]['success'],r[0]['min_distance_m'],'seconds',time.perf_counter()-start,flush=True)
  comparisons=[]
  for a,b in [('30','15'),('15','7.5')]:
   x,y=out[a],out[b];rel=max(abs(x[k]-y[k])/max(abs(y[k]),1) for k in ['fuel_kg','time_s','exposure_s']);dist=float(np.linalg.norm(np.array(x['state'][:2])-y['state'][:2]))
   comparisons.append(dict(coarse=a,fine=b,relative=rel,endpoint_m=dist,passed=x['success']==y['success'] and rel<=.03 and dist<=200))
  rows.append(dict(case_id=caseid,method=method,index=idx,results=out,comparisons=comparisons));atomic(ROOT/'validation/old_frozen_regression.json',rows)
  print(comparisons,flush=True)
  if method=='aco':
   fields=[Perturbation('benchmark-v3',caseid,501,i,[.25,.075,.075]) for i in range(32)];batch=np.repeat(np.asarray(u)[None,:,:],32,axis=0);reference=None
   for workers in [1,2,4,6]:
    variant=copy.deepcopy(c);variant['execution']['workers']=workers
    start=time.perf_counter();r,_=simulate(batch,case,env,variant,field=fields);wall=time.perf_counter()-start
    if reference is None:reference=digest(r)
    equal=digest(r)==reference
    bench.append(dict(case_id=caseid,workers=workers,scenarios=32,seconds=wall,identical=equal));print('BENCH',bench[-1],flush=True)
   atomic(ROOT/'validation/engine_benchmark.json',bench)
assert all(x['passed'] for r in rows for x in r['comparisons'])
assert all(x['identical'] for x in bench)
