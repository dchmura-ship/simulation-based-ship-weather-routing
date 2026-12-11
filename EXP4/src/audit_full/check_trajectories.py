import sys,json,gzip,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from experiment import task_plan,identity
from result_codec import unpack_array
# Cache-only audit: netCDF4 is used solely by prepare(), not Environment.
# Load the unchanged Environment class without the unused blocked native import.
# Production files and the recorded computation identity remain unchanged.
import ast,types
tree=ast.parse((ROOT/'environment.py').read_text())
tree.body=[node for node in tree.body if not (isinstance(node,ast.Import) and any(a.name=='netCDF4' for a in node.names)) and not (isinstance(node,ast.FunctionDef) and node.name=='prepare')]
module=types.ModuleType('environment');module.__file__=str(ROOT/'environment.py')
exec(compile(tree,module.__file__,'exec'),module.__dict__);sys.modules['environment']=module
from simulator import Simulator
from environment import Environment
c=json.loads((ROOT/'config.json').read_text());m=json.loads((ROOT/'data/manifest.json').read_text());rh=identity(c,m)
base=ROOT/'results'/rh[:12]/'full_w6';env=Environment();checks=[];failures=[];start=time.time()
for t in task_plan(c,m,'full','main'):
 if t['restart']!=0:continue
 try:
  with gzip.open(base/(t['task_id']+'.json.gz'),'rt') as f:r=json.load(f)
  F=unpack_array(r['F']);G=unpack_array(r['G']);M=unpack_array(r['metrics']['numeric']);cols=r['metrics']['columns'];metrics={k:M[:,i] for i,k in enumerate(cols)}
  assert (F>=0).all()
  np.testing.assert_array_equal(F[:,0],metrics['fuel_proxy_s']);np.testing.assert_array_equal(F[:,1],metrics['exposure_s'])
  np.testing.assert_allclose(metrics['co2_proxy'],3.2*metrics['fuel_proxy_s'],rtol=1e-14)
  np.testing.assert_allclose(metrics['exposure_s'],metrics['wave_exposure_s']+metrics['current_exposure_s'],rtol=1e-14)
  ok=G.ravel()<=0; assert (metrics['distance_m'][ok]<=2000.00001).all()
  assert ((metrics['arrival_time_s'][ok]>=0)&(metrics['arrival_time_s'][ok]<=7200)).all()
  selected=r['X']['indices']; controls=unpack_array(r['X']['selected']); ids=[0,len(selected)-1] if len(selected)>1 else [0];X=controls[ids];idx=np.asarray(selected)[ids]
  assert (abs(X[:,::2])<=.30000000001).all() and (X[:,1::2]>=.19999999999).all() and (X[:,1::2]<=1.00000000001).all()
  sim=Simulator(c,t['case'],t['scenario'],env=env);newF,newG,_=sim.evaluate(X)
  np.testing.assert_allclose(newF,F[idx],rtol=1e-12,atol=1e-9);np.testing.assert_allclose(newG,G[idx],rtol=1e-12,atol=1e-7)
  checks.append({'task_id':t['task_id'],'method':t['method'],'case_id':t['case']['case_id'],'scenario':t['scenario'],'routes':len(idx),'max_absolute_F_error':float(abs(newF-F[idx]).max()),'max_absolute_G_error':float(abs(newG-G[idx]).max())})
 except Exception as e:failures.append({'task_id':t['task_id'],'error':repr(e)})
 if (len(checks)+len(failures))%24==0:print('trajectory tasks',len(checks),'failures',len(failures),flush=True)
out={'checked_tasks':len(checks),'checked_metric_rows':len(checks)*12000,'resimulated_routes':sum(r['routes'] for r in checks),'failures':failures,'checks':checks,'seconds':time.time()-start,'note':'Independent validation evaluations excluded from optimization budget.'}
(Path(__file__).parent/'trajectory_checks.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items() if k!='checks'}),flush=True)
