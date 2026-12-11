"""Strict CMEMS / AIS experiment. Run only after a qualified case exists."""
import argparse, json
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
import xarray as xr
from scipy.interpolate import RegularGridInterpolator
from pymoo.core.problem import ElementwiseProblem
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.optimize import minimize
from pymoo.indicators.hv import HV
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
from audit import FILES

SCENARIOS=['full','waves','currents']
DT=1800.
INTEGRATION_DT=30.
R=6371000.

class InvalidEnvironment(ValueError): pass

class Environment:
    def __init__(self, files=FILES):
        self.fields={}
        self.bounds={}
        self.masks={}
        for product, variables in [('waves',['VHM0']),('currents',['uo','vo'])]:
            with xr.open_dataset(files[product]) as ds:
                for var in variables:
                    a=ds[var]
                    if 'depth' in a.dims:
                        a=a.isel(depth=int(np.argmin(np.abs(ds.depth.values))))
                    a=a.transpose('time','latitude','longitude').sortby(['time','latitude','longitude'])
                    axes=(a.time.values.astype('datetime64[s]').astype(float),a.latitude.values,a.longitude.values)
                    values=a.values
                    self.fields[var]=RegularGridInterpolator(axes,values,bounds_error=False,fill_value=np.nan)
                    self.bounds[var]=[(float(x.min()),float(x.max())) for x in axes]
                    # Persistent missing cells are a conservative wet-mask proxy, not an authoritative coastline.
                    self.masks[var]=RegularGridInterpolator(axes[1:],np.all(~np.isfinite(values),axis=0).astype(float),bounds_error=False,fill_value=1.)
    def sample(self,t,lon,lat,scenario='full'):
        return tuple(self.sample_many(np.array([[t,lat,lon]]),scenario)[0])
    def sample_many(self,points,scenario='full'):
        vals={}
        # Validate both products even if a forcing is disabled.
        for var,fn in self.fields.items():
            p=np.asarray(points)
            if any(np.any((p[:,i]<lo)|(p[:,i]>hi)) for i,(lo,hi) in enumerate(self.bounds[var])):
                raise InvalidEnvironment(var+':outside_time' if np.any((p[:,0]<self.bounds[var][0][0])|(p[:,0]>self.bounds[var][0][1])) else var+':outside_grid')
            if np.any(self.masks[var](p[:,1:])>0):
                raise InvalidEnvironment(var+':persistent_missing_mask')
            val=fn(p)
            if not np.all(np.isfinite(val)): raise InvalidEnvironment(var+':missing_data')
            vals[var]=val
        return np.column_stack((np.zeros(len(p)) if scenario=='currents' else vals['VHM0'],np.zeros(len(p)) if scenario=='waves' else vals['uo'],np.zeros(len(p)) if scenario=='waves' else vals['vo']))

def first_arrival_fraction(pos,nxt,goal,radius=2000.):
    offset=pos-goal; vec=nxt-pos
    c=float(offset@offset-radius**2)
    if c<=0: return 0.
    a=float(vec@vec)
    if a==0: return None
    b=2*float(offset@vec); discriminant=b*b-4*a*c
    if discriminant<0: return None
    root=(-b-np.sqrt(discriminant))/(2*a)
    return float(root) if 0<=root<=1 else None

def simulate(control,scenario,case,env):
    integration_dt=INTEGRATION_DT
    control=np.repeat(np.asarray(control).reshape(-1,2),int(DT/integration_dt),axis=0)
    start=np.array(case['start']); target=np.array(case['target'])
    scale=np.array([R*np.pi/180*np.cos(np.deg2rad((start[1]+target[1])/2)),R*np.pi/180])
    pos=start*scale; goal=target*scale
    epoch=pd.Timestamp(case['start_utc']).timestamp()
    v=5.; fuel=risk=elapsed=0.; reason=''; minimum=float(np.linalg.norm(pos-goal))
    track=[{'elapsed_s':0.,'lon':start[0],'lat':start[1]}]
    capped_steps=0; capped_seconds=0.; heading_updates=0
    for step_index,(d,p) in enumerate(np.asarray(control).reshape(-1,2)):
        try: w,cx,cy=env.sample(epoch+elapsed,*(pos/scale),scenario)
        except InvalidEnvironment as e: reason=str(e); break
        if step_index % int(DT/integration_dt)==0:
            psi=np.arctan2(*(goal-pos)[::-1])+d
            heading_updates+=1
        proposed_speed=v+integration_dt*(4000*p-.002*v*v-2.5*w*v*abs(np.cos(psi)))/5e4
        v=float(np.clip(proposed_speed,.5,15.))
        nxt=pos+integration_dt*(v*np.array([np.cos(psi),np.sin(psi)])+np.array([cx,cy]))
        arrival=first_arrival_fraction(pos,nxt,goal)
        used_fraction=1. if arrival is None else arrival
        nxt=pos+used_fraction*(nxt-pos)
        step_dt=integration_dt*used_fraction
        # Check every <=500 m and <=60 s along the step, including its endpoint.
        subdivisions=max(1,int(np.ceil(np.linalg.norm(nxt-pos)/500)),int(np.ceil(step_dt/60)))
        try:
            fractions=np.linspace(0,1,subdivisions+1)[1:]
            locations=(pos+fractions[:,None]*(nxt-pos))/scale
            if hasattr(env,'sample_many'):
                env.sample_many(np.column_stack((epoch+elapsed+fractions*step_dt,locations[:,1],locations[:,0])),scenario)
            else:
                for a,loc in zip(fractions,locations): env.sample(epoch+elapsed+a*step_dt,*loc,scenario)
        except InvalidEnvironment as e: reason=str(e); break
        vec=nxt-pos
        fraction=np.clip(np.dot(goal-pos,vec)/max(np.dot(vec,vec),1e-20),0,1)
        minimum=min(minimum,float(np.linalg.norm(pos+fraction*vec-goal)))
        pos=nxt; elapsed+=step_dt; fuel+=p*p*step_dt; risk+=(step_dt/DT)*(w*w+.05*v*v)
        capped_steps+=int(proposed_speed>=15.)
        capped_seconds+=step_dt*int(proposed_speed>=15.)
        track.append({'elapsed_s':elapsed,'lon':pos[0]/scale[0],'lat':pos[1]/scale[1], 'step_start_s':step_index*integration_dt,'speed_m_s':v,'unclipped_speed_m_s':float(proposed_speed),'upper_cap':bool(proposed_speed>=15.),'heading_rad':float(psi),'control_index':step_index//int(DT/integration_dt),'power':float(p)})
        if arrival is not None: break
    final=float(np.linalg.norm(pos-goal)); feasible=not reason and final<=2000+1e-6
    if not feasible and not reason: reason='arrival_not_reached'
    return dict(F=[fuel,elapsed,risk],G=[0. if feasible else max(0.,final-2000)/2000,float(bool(reason and reason!='arrival_not_reached'))],co2=3.2*fuel,feasible=feasible,final_distance_m=final,minimum_distance_m=minimum,horizon_fraction=elapsed/(len(control.reshape(-1,2))*integration_dt),reason=reason,track=track,completed_steps=len(track)-1,capped_steps=capped_steps,capped_time_fraction=capped_seconds/elapsed if elapsed else 0.,heading_updates=heading_updates)

def main():
    global INTEGRATION_DT
    ap=argparse.ArgumentParser(); ap.add_argument('--case',type=Path,required=True); ap.add_argument('--out',type=Path,required=True); ap.add_argument('--full',action='store_true'); ap.add_argument('--integration-dt',type=int,choices=[30,15],default=30); args=ap.parse_args(); INTEGRATION_DT=float(args.integration_dt)
    case=json.loads(args.case.read_text(encoding='utf-8'))
    if not case.get('qualified') or not case.get('timezone_confirmed'): raise ValueError('AIS case/time zone is not qualified; real-data optimization prohibited')
    env=Environment(); n=case.get('steps',40)
    # Independent prerequisite: full horizon at all stored AIS positions.
    positions=np.asarray(case['coverage_positions'])
    for t in np.arange(0,n*DT+1,DT):
        env.sample_many(np.column_stack((np.full(len(positions),pd.Timestamp(case['start_utc']).timestamp()+t),positions[:,1],positions[:,0])))
    args.out.mkdir(parents=True,exist_ok=False)
    pop,gens,runs=(60,40,30) if args.full else (12,5,3)
    scale=np.array([n*DT,n*DT,n*(case['max_wave']**2+.05*15**2)])
    config=dict(version='7',integration_dt=INTEGRATION_DT,integration_steps=int(n*DT/INTEGRATION_DT),control_interval_s=DT,heading_update_interval_s=DT,exposure_rule='sum((wave^2+0.05*speed^2)*elapsed_step/1800)',arrival_rule='first segment-circle intersection; fractional time, fuel and exposure',population=pop,generations=gens,runs=runs,seeds=list(range(42,42+runs)),steps=n,dt=DT,arrival_radius_m=2000,normalization=scale.tolist(),reference=[1.1]*3,case=case)
    (args.out/'config.json').write_text(json.dumps(config,indent=2))
    rows=[]
    for s in SCENARIOS:
        for seed in config['seeds']:
            reasons=Counter()
            class Problem(ElementwiseProblem):
                def __init__(self): super().__init__(n_var=n*2,n_obj=3,n_ieq_constr=2,xl=np.tile([-.45,.05],n),xu=np.tile([.45,1.],n))
                def _evaluate(self,x,out,*a,**kw):
                    r=simulate(x,s,case,env); out['F']=r['F']; out['G']=r['G']; reasons.update([r['reason'] or 'feasible'])
            result=minimize(Problem(),NSGA2(pop_size=pop),('n_gen',gens),seed=seed,verbose=False)
            evaluated=[simulate(x,s,case,env) for x in result.pop.get('X')]
            valid=np.array([r['F'] for r in evaluated if r['feasible']]).reshape(-1,3)
            front=valid[NonDominatedSorting().do(valid,only_non_dominated_front=True)] if len(valid) else valid
            pd.DataFrame(front,columns=['raw_fuel','time_s','exposure']).to_csv(args.out/f'front_{s}_{seed}.csv',index=False)
            hv=float(HV(ref_point=np.ones(3)*1.1)(valid/scale)) if len(valid) else 0.
            best=min(evaluated,key=lambda r:(not r['feasible'],r['F'][0] if r['feasible'] else r['final_distance_m']))
            pd.DataFrame(best['track']).to_csv(args.out/f'track_{s}_{seed}.csv',index=False)
            np.savez_compressed(args.out/f'controls_{s}_{seed}.npz',X=result.pop.get('X'),F=result.pop.get('F'),G=result.pop.get('G'))
            (args.out/f'population_{s}_{seed}.json').write_text(json.dumps(evaluated,indent=2))
            rows.append(dict(scenario=s,seed=seed,evaluations=int(result.algorithm.evaluator.n_eval),hv3d=hv,successful_run=bool(len(valid)),**{k:v for k,v in best.items() if k!='track'},evaluation_reasons=dict(reasons)))
            print(s,seed,hv,best['final_distance_m'],flush=True)
    (args.out/'results.json').write_text(json.dumps(rows,indent=2))
    pd.DataFrame(rows).to_csv(args.out/'results.csv',index=False)
    pd.DataFrame(rows).groupby('scenario').agg(success_rate=('successful_run','mean'),hv3d_mean=('hv3d','mean')).to_csv(args.out/'summary.csv')
    from plot_results import plot
    plot(args.case,args.out)

if __name__=='__main__': main()
