import time,math
import numpy as np
from scipy.integrate import solve_ivp
from common import ROOT,read,atomic
from environment import Environment
from model import derivative,simulate,coordinates
c=read(ROOT/'config.json');env=Environment(c);fixture=read(ROOT/'prepared/numerical_regression.json')
results=[]
for row in [fixture[1],fixture[2]]:
 case=row['case'];controls=np.array(row['controls']);scale,target=coordinates(case);m=c['model'];hold=c['simulation']['hold_s'];radius=c['simulation']['goal_radius_m']
 y=np.array([0,0,case['initial_state']['speed_through_water_m_s'],np.deg2rad(case['initial_state']['heading_used_deg']),0,0.]);t=0.;arrived=False;fuel=0.;start=time.perf_counter()
 def event(t,y):return np.linalg.norm(y[:2]-target)-radius
 event.terminal=True;event.direction=-1
 for k,u in enumerate(controls):
  end=min((k+1)*hold,case['horizon_s'])
  if end<=t:break
  def f(t,y):
   ll=case['start']+y[:2]/scale;e,err=env.sample(np.array([case['epoch']+t]),np.array([ll[0]]),np.array([ll[1]]))
   if err[0]!='ok':raise RuntimeError(err)
   return np.r_[derivative(y[None,:5],u[None,:],e,m)[0],(e[0,0]/c['simulation']['exposure_scale_m'])**2]
  sol=solve_ivp(f,[t,end],y,method='DOP853',rtol=1e-10,atol=[1e-6,1e-6,1e-10,1e-11,1e-13,1e-7],max_step=10,events=event)
  assert sol.success
  duration=sol.t[-1]-t;fuel+=(u[1]*m['max_shaft_w']/1000+m['hotel_kw'])*duration/3600*m['sfoc_kg_kwh'];y=sol.y[:,-1];t=sol.t[-1]
  if len(sol.t_events[0]):arrived=True;break
 actual,_=simulate(controls,case,env,c);actual=actual[0]
 error=float(np.linalg.norm(np.array(actual['state'][:2])-y[:2]));relative=max(abs(actual['fuel_kg']-fuel)/max(fuel,1),abs(actual['time_s']-t)/max(t,1),abs(actual['exposure_s']-y[5])/max(y[5],1))
 result=dict(case_id=case['case_id'],method=row['method'],oracle='SciPy DOP853; separate Python RHS/interpolator; max_step10 rtol1e-10',success_equal=arrived==actual['success'],position_difference_m=error,max_relative_cost=relative,wall_s=time.perf_counter()-start)
 result['passed']=result['success_equal'] and error<1 and relative<1e-4;results.append(result);atomic(ROOT/'validation/independent_oracle.json',results);print(result,flush=True)
assert all(r['passed'] for r in results)
