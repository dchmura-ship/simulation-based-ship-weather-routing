import sys,json,gzip,time,csv,itertools
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
from scipy.stats import wilcoxon
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiment import task_plan,identity
from result_codec import unpack_array
OUT=Path(__file__).resolve().parent
c=json.loads((ROOT/'config.json').read_text()); manifest=json.loads((ROOT/'data/manifest.json').read_text())
rh=identity(c,manifest); base=ROOT/'results'/rh[:12]/'full_w6'
plan={t['task_id']:t for t in task_plan(c,manifest,'full')}
rows=[]; errors=[]; seen=set(); bounds={}; reasons=Counter(); start=time.time()
for n,p in enumerate(base.glob('*.json.gz'),1):
 try:
  with gzip.open(p,'rt',encoding='utf8') as f:r=json.load(f)
  t=r['task']; tid=t['task_id']; assert tid not in seen; seen.add(tid)
  assert t==plan[tid] and r['run_hash']==rh and r['complete'] is True
  b=t['budget']; assert r['evaluations']==b and r['counts']['optimization']==b
  F=unpack_array(r['F']); G=unpack_array(r['G']).ravel(); M=unpack_array(r['metrics']['numeric']); X=unpack_array(r['X']['selected'])
  assert F.shape==(b,2) and G.shape==(b,) and len(M)==b and r['X']['total_candidates']==b
  assert np.isfinite(F).all() and np.isfinite(G).all() and np.isfinite(X).all()
  feasible=G<=0; assert np.array_equal(feasible,r['metrics']['feasible'])
  assert abs(feasible.mean()-r['candidate_feasibility'])<1e-12
  ix=np.array(r['front_indices'],dtype=int); front=np.asarray(r['front']).reshape(-1,2)
  assert np.array_equal(front,F[ix]) and feasible[ix].all()
  # Independent two-objective Pareto check, including tied points.
  fi=np.flatnonzero(feasible); ordered=fi[np.lexsort((F[fi,1],F[fi,0]))]; expected=[]; best=float('inf'); last=None
  for j in ordered:
   pair=tuple(F[j]);
   if pair[1]<best or pair==last: expected.append(int(j));best=pair[1];last=pair
  assert set(expected)==set(ix.tolist()),'front mismatch'
  assert r['history'][-1]['evaluations']==b
  assert all(a['evaluations']<z['evaluations'] for a,z in zip(r['history'],r['history'][1:]))
  group=(t['stage'],t['case']['case_id'],t['scenario'],json.dumps({k:v for k,v in t['extra'].items() if k.startswith('nomoto')},sort_keys=True))
  for h in r['history']:
   if h['front']:
    a=np.asarray(h['front']); lo=a.min(0); hi=a.max(0)
    if group in bounds: lo=np.minimum(lo,bounds[group][0]);hi=np.maximum(hi,bounds[group][1])
    bounds[group]=(lo,hi)
  row={k:t[k] for k in ['task_id','stage','scenario','D','method','restart','budget']}
  row.update(case_id=t['case']['case_id'],mmsi=t['case']['mmsi'],extra=json.dumps(t['extra'],sort_keys=True),population=t['population'],success=bool(len(ix)),candidate_feasibility=float(feasible.mean()),seconds=r['worker_total_seconds'],front_size=len(ix),group=group,front=front.tolist())
  rows.append(row); reasons.update(r['reasons'])
 except Exception as e:errors.append({'file':str(p),'error':repr(e)})
 if n%500==0: print(f'checked {n}/{len(plan)}, errors={len(errors)}, elapsed={time.time()-start:.0f}s',flush=True)
missing=sorted(set(plan)-seen)
for r in rows:
 front=np.asarray(r.pop('front')).reshape(-1,2); group=r.pop('group'); hv=0.
 if len(front):
  lo,hi=bounds[group]; a=(front-lo)/np.maximum(hi-lo,1e-9); a=a[np.argsort(a[:,0])]; y=1.1
  for x,z in a:
   if x<1.1 and z<y:hv+=(1.1-x)*(y-z);y=z
 r['hypervolume']=float(hv)
with (OUT/'runs_checked.csv').open('w',newline='',encoding='utf8') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
groups=defaultdict(list)
for r in rows:groups[(r['stage'],r['scenario'],r['D'],r['method'])].append(r)
summary=[]
for key,rs in sorted(groups.items()):
 summary.append(dict(zip(['stage','scenario','D','method'],key))|{'runs':len(rs),'success_rate':float(np.mean([r['success'] for r in rs])),'candidate_feasibility':float(np.mean([r['candidate_feasibility'] for r in rs])),'mean_hv':float(np.mean([r['hypervolume'] for r in rs])),'mean_seconds':float(np.mean([r['seconds'] for r in rs]))})
tests=[]
for stage,scenario,D in sorted(set((r['stage'],r['scenario'],r['D']) for r in rows)):
 rs=[r for r in rows if (r['stage'],r['scenario'],r['D'])==(stage,scenario,D)]
 cases=defaultdict(list)
 for r in rs:cases[(r['method'],r['mmsi'],r['case_id'])].append(r['hypervolume'])
 ships=defaultdict(list)
 for (method,ship,case),v in cases.items():ships[(method,ship)].append(np.mean(v))
 means={k:float(np.mean(v)) for k,v in ships.items()}; family=[]
 for a,b in itertools.combinations(sorted(set(r['method'] for r in rs)),2):
  ids=sorted(set(s for m,s in means if m==a)&set(s for m,s in means if m==b));d=np.array([means[a,s]-means[b,s] for s in ids]);pv=float(wilcoxon(d).pvalue) if np.any(d) else 1.
  family.append({'stage':stage,'scenario':scenario,'D':D,'a':a,'b':b,'n_ships':len(ids),'mean_hv_difference':float(d.mean()),'p':pv})
 mx=0
 for rank,row in enumerate(sorted(family,key=lambda x:x['p'])):mx=max(mx,min(1,row['p']*(len(family)-rank)));row['p_holm']=mx
 tests.extend(family)
out={'run_hash':rh,'planned':len(plan),'files_seen':len(seen),'valid':len(rows),'missing':missing,'errors':errors,'evaluations':sum(r['budget'] for r in rows),'reason_counts':dict(reasons),'summary':summary,'paired_ship_hv_tests':tests,'elapsed_seconds':time.time()-start,'note':'Independent streaming audit; HV normalized with pooled checkpoint bounds as configured; no optimizer rerun.'}
(OUT/'audit_results.json').write_text(json.dumps(out,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in out.items() if k not in ['summary','paired_ship_hv_tests','reason_counts']},indent=2),flush=True)
