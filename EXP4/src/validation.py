import copy,json,time,subprocess,sys
import numpy as np
from common import ROOT,atomic_json
from simulator import Simulator
from experiment import read_result,identity,execute,task_plan

class ConstantEnvironment:
    def __init__(self,u=0,v=0,wave=0,missing=False): self.u=u; self.v=v; self.wave=wave; self.missing=missing
    def sample(self,t,lon,lat,scenario='full'):
        shape=np.broadcast_arrays(t,lon,lat)[0].shape; z=np.zeros(shape)
        return {'uo':z+(self.u if scenario!='waves' else 0),'vo':z+(self.v if scenario!='waves' else 0),'VHM0':z+(self.wave if scenario!='currents' else 0),'wave_sin':z,'wave_cos':z+1,'u10':z,'v10':z,'outside':z.astype(bool),'missing':np.full(shape,self.missing),'land_mask_proxy':z.astype(bool)}
def unit(c):
    import pandas as pd
    times=pd.Series(pd.to_datetime(['01/02/2026 00:00:00','01/02/2026 00:00:01'],format=c['ais']['time_format'],utc=True))
    epoch=times.dt.as_unit('ns').astype('int64')//10**9
    assert epoch.tolist()==[1769904000,1769904001]
    tests=['AIS timestamp conversion independent of pandas datetime precision']; case={'case_id':'synthetic_test_only','mmsi':0,'lon':15.,'lat':55.,'goal_lon':15.8,'goal_lat':55.,'start_utc_s':1769904000,'sog_ms':5.,'cog_deg':90.,'horizon_s':7200}
    local=copy.deepcopy(c); local['simulation']['arrival_radius_m']=1.
    env=ConstantEnvironment(); outputs=[]
    for D in [20,40,80,120,160]:
        sim=Simulator(local,case,'full',env); controls=np.tile([0.,.65],D//2); F,G,m=sim.evaluate([controls],trace=True); outputs.append((F,G,m))
    for x in outputs[1:]: np.testing.assert_allclose(x[0],outputs[0][0],rtol=0,atol=0); np.testing.assert_allclose(x[1],outputs[0][1],rtol=0,atol=0)
    tests.append('Constant control exactly invariant over D=20,40,80,120,160')
    sim=Simulator(local,case,'full',env); xy=sim.forward.transform(*outputs[0][2][0]['trajectory'][-1][:2]); np.testing.assert_allclose(xy,[36000,0],atol=.001); tests.append('5 m/s x 7200 s = 36000 m')
    np.testing.assert_allclose(outputs[0][0][0,0],.65**3*7200); tests.append('Fuel proxy integral uses dt in seconds')
    # Shift goal onto straight route; verify earlier arrival and circle intersection.
    close=copy.deepcopy(case); close['goal_lon'],close['goal_lat']=sim.inverse.transform(15000,0)
    s=Simulator(local,close,'full',env); _,G,m=s.evaluate([np.tile([0.,.65],10)])
    assert m[0]['feasible'] and abs(m[0]['arrival_time_s']-2999.8)<1e-6 and G[0,0]==0; tests.append('Within-step first arrival is detected and feasible G is exactly zero')
    try: Simulator(local,case,'full',ConstantEnvironment(missing=True))
    except ValueError: tests.append('Missing initial environment rejected, never replaced by zero')
    else: raise AssertionError('Missing-data handling')
    s=Simulator(local,case,'full',ConstantEnvironment(u=1)); assert abs(s.speed0-4)<1e-12; tests.append('Initial SOG converted by subtracting current')
    return tests
def verify(c,manifest):
    tests=unit(c); base=ROOT/c['output_dir']/identity(c,manifest)[:12]
    reference={p.name:read_result(p) for p in (base/'pilot_w1').glob('*.json.gz')}; comparisons=[]
    for r in reference.values():
        assert r['evaluations']==r['task']['budget']==r['counts']['optimization']
        assert np.isfinite(np.array(r['F'])).all()
        assert ((np.array(r['G']).ravel()<=0)==np.array([m['feasible'] for m in r['metrics']])).all()
    tests.append('Every pilot result: finite objectives, exact budget, identical feasibility flag and constraint')
    for workers in [4,6]:
        for p in (base/f'pilot_w{workers}').glob('*.json.gz'):
            other=read_result(p); original=reference[p.name]
            for key in ['X','F','G','front','metrics','reasons']: assert original[key]==other[key],(workers,p.name,key)
            comparisons.append({'workers':workers,'task_id':other['task']['task_id'],'exact_match':True})
    atomic_json(ROOT/'audit/validation.json',{'unit_tests':tests,'parallel_comparisons':comparisons,'status':'passed','comparison_count':len(comparisons)})
    print(f'Passed {len(tests)} simulator tests; {len(comparisons)} parallel comparisons')
if __name__=='__main__':
    from common import config
    print(unit(config()))
