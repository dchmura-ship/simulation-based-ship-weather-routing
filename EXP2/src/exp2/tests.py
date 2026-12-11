import unittest
import time
from pathlib import Path
import numpy as np
from .common import load_config,Frame,arrival_fraction,write_json
from .environment import Field,CoverageError
from .model import simulate,rates,convert_path
from .graph import search,edge_cost
from .optimize import run

def fixture(length=12000):
    c=load_config(Path(__file__).resolve().parents[1]/'config.json')
    c['simulation']['control_waypoints']=3;c['graph']['max_expansions']=30000
    case=dict(case_id='synthetic',mmsi=0,start=[15.,55.],target=[15.+length/(111194.92664455874*np.cos(np.deg2rad(55))),55.],epoch=0.,horizon_s=10000.,corridor_half_width_m=4000.,initial_state=dict(speed_through_water_m_s=6.,heading_local_rad=0.),coverage={k:dict(min=0.,max=6. if k=='VHM0' else .5) for k in ['VHM0','uo','vo']})
    return c,case

class SyntheticEnvironment:
    def __init__(self,case,kind='constant'):
        self.frame=Frame(case['start'],case['target']);self.kind=kind
    def at(self,t,ll):
        xy=self.frame.local(ll);times=np.broadcast_to(t,len(xy));wave=np.full(len(xy),1.)
        if self.kind in ['changing','corridors']:
            y=xy[:,1];wave=np.where(y>500,.2,np.where(y<-500,1.,3.))
            if self.kind=='changing':wave=np.where((y>500)&(times>600),5.,wave)
        if self.kind=='missing':raise CoverageError('missing_data')
        return np.column_stack((wave,np.zeros((len(xy),2))))

class Tests(unittest.TestCase):
    def test_time_space_interpolation(self):
        t=np.array([1000,4600]);y=np.array([54,56]);x=np.array([14,16]);tt,yy,xx=np.meshgrid(t,y,x,indexing='ij')
        f=Field((t,y,x),tt/3600+2*yy+3*xx)
        self.assertAlmostEqual(f.sample([[2800,55,15]])[0],2800/3600+110+45)
        for p in [[999,55,15],[4601,55,15],[2000,57,15],[2000,55,17]]:
            with self.assertRaises(CoverageError):f.sample([p])
    def test_missing_is_not_zero(self):
        a=np.ones((2,2,2));a[0,0,0]=np.nan;f=Field(([0,1],[0,1],[0,1]),a)
        with self.assertRaises(CoverageError):f.sample([[.5,.5,.5]])
    def test_first_arrival_between_samples(self):
        self.assertAlmostEqual(arrival_fraction(np.array([0,0]),np.array([20,0]),np.array([10,0]),1),.45)
        self.assertIsNone(arrival_fraction(np.array([0,2]),np.array([20,2]),np.array([10,0]),1))
    def test_reference_units_and_design_power(self):
        c,_=fixture();m=c['model'];f,e,p=rates(6.,0.,np.array([0.,0.]),m)
        self.assertAlmostEqual(p,800.)
        self.assertAlmostEqual(f*3600,(800+30)*.2)
        self.assertEqual(e,0.)
    def test_simulation_arrival_and_dt(self):
        c,case=fixture();env=SyntheticEnvironment(case);x=np.r_[np.zeros(3),np.full(4,6.)]
        a=simulate(x,case,env,c,dt=30);b=simulate(x,case,env,c,dt=15)
        self.assertTrue(a['feasible']);self.assertTrue(b['feasible'])
        expected=(Frame(case['start'],case['target']).length-c['simulation']['goal_radius_m'])/6
        self.assertAlmostEqual(a['arrival_time_s'],expected,places=6)
        np.testing.assert_allclose(a['F'],b['F'],rtol=1e-8)
    def test_failed_environment_separate_raw_objectives(self):
        c,case=fixture();r=simulate(np.r_[np.zeros(3),np.full(4,6.)],case,SyntheticEnvironment(case,'missing'),c)
        self.assertFalse(r['feasible']);self.assertEqual(r['reason'],'missing_data');self.assertGreater(r['G'],0);self.assertEqual(r['F'],[0.,0.,0.])
    def test_diagonal_actual_duration(self):
        c,case=fixture();frame=Frame(case['start'],case['target']);env=SyntheticEnvironment(case)
        _,a=edge_cost(np.array([0.,0.]),np.array([2000.,0.]),0,case,frame,env,c,True)
        _,b=edge_cost(np.array([0.,0.]),np.array([2000.,2000.]),0,case,frame,env,c,True)
        self.assertAlmostEqual(b/a,np.sqrt(2))
    def test_static_dynamic_constant_fields(self):
        c,case=fixture();env=SyntheticEnvironment(case)
        for spacing in [2000.,4000.]:
            for tb in [300.,900.]:
                a=search(case,env,c,spacing,tb,False);b=search(case,env,c,spacing,tb,True)
                self.assertEqual(a['status'],'found');self.assertEqual(a['local_path'],b['local_path']);self.assertAlmostEqual(a['search_cost'],b['search_cost'])
    def test_dynamic_changes_route(self):
        c,case=fixture();env=SyntheticEnvironment(case,'changing')
        a=search(case,env,c,2000.,300.,False);b=search(case,env,c,2000.,300.,True)
        self.assertEqual(a['status'],'found');self.assertEqual(b['status'],'found')
        self.assertNotEqual(a['local_path'],b['local_path'])
        self.assertGreater(np.max(np.array(a['local_path'])[:,1]),0)
        self.assertLess(np.min(np.array(b['local_path'])[:,1]),0)
    def test_standard_nsga_budget_and_pair(self):
        c,case=fixture(3000);env=SyntheticEnvironment(case);case['horizon_s']=1000
        seed=np.r_[np.zeros(3),np.full(4,6.)]
        a=run(case,env,c,42,seed,False,8,16);b=run(case,env,c,42,seed,True,8,16)
        self.assertEqual(a['actual_simulator_calls'],16);self.assertEqual(b['actual_simulator_calls'],16)
        self.assertEqual(a['initial_population_common_sha256'],b['initial_population_common_sha256'])
        self.assertEqual(b['seed_initial_evaluation']['evaluation'],1)
        self.assertEqual([h['evaluations'] for h in b['convergence']],[8,16])
        self.assertAlmostEqual(b['convergence'][-1]['hv'],b['hv'])
        self.assertGreater(b['resources']['rss_peak_sampled_bytes'],0)
    def test_fallback_is_identical_procedure(self):
        c,case=fixture(3000);env=SyntheticEnvironment(case);case['horizon_s']=1000
        a=run(case,env,c,45,None,False,8,8);b=run(case,env,c,45,None,True,8,8)
        self.assertEqual(a['final_population'],b['final_population']);self.assertEqual(a['final_F'],b['final_F']);self.assertTrue(b['fallback'])
    def test_checkpoint_reuse_integrity_and_interruption(self):
        import tempfile
        from .checkpoints import Jobs
        from .common import write_json
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);jobs=Jobs(p,'fixed');counter=[]
            result=jobs.do('job.json',lambda:(counter.append(1) or {'calls':2}))
            self.assertEqual(jobs.do('job.json',lambda:None),result);self.assertEqual(len(counter),1)
            write_json(p/'active_job.json',{'job':'unfinished','simulator_calls_completed_lower_bound':10})
            jobs=Jobs(p,'fixed');self.assertTrue((p/'interrupted_jobs.json').exists())
            write_json(p/'job.json',{'tampered':True})
            with self.assertRaises(ValueError):jobs.do('job.json',lambda:None)
    def test_holm_and_descriptives(self):
        from .report import holm,paired_inference
        from .extended_report import describe
        p=holm({'a':{'p_value':.01},'b':{'p_value':.04},'c':{'p_value':.03}})
        self.assertAlmostEqual(p['a']['p_holm'],.03);self.assertAlmostEqual(p['b']['p_holm'],.06)
        self.assertAlmostEqual(describe([1,2,3])['sd'],1.)
        self.assertEqual(describe([np.nan])['n'],0)
        r=paired_inference([1,1,1,1,1],100,42,['low','low','middle','high','high'])
        self.assertEqual(r['ci95'],[1.,1.]);self.assertEqual(r['p_value'],.0625)
    def test_stratified_manifest(self):
        from .common import read_json
        p=Path(__file__).resolve().parents[1];m=read_json(p/'prepared/manifest.json');c=read_json(p/'config.json')
        cases=m['cases'];self.assertEqual(len(cases),30);self.assertEqual(len({r['mmsi'] for r in cases}),30)
        for g in ['low','middle','high']:self.assertEqual(sum(r['variability_group']==g for r in cases),10)
        self.assertFalse(set(r['mmsi'] for r in cases)&set(c['selection']['excluded_pilot_mmsi']))
        self.assertEqual(len(m['pilot_case_ids']),5)
    def test_scaling_pipeline_separate_budgets(self):
        import tempfile
        from .scaling import benchmark
        from .checkpoints import Jobs
        from .common import read_json
        c,case=fixture(2000);case['horizon_s']=600;case['variability_group']='low'
        c['scaling']=dict(case_count=1,population_sizes=[4,8],fixed_budget=8,budget_levels=[8,16],fixed_population=4,repeats=1,seed_base=10)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);r=benchmark(c,{'cases':[case]},SyntheticEnvironment(case),p,Jobs(p,'test'))
            self.assertEqual(r['actual_simulator_calls'],40);self.assertEqual(r['jobs'],4)
            self.assertTrue(read_json(p/'scaling_summary.json')['complete']);self.assertTrue((p/'scaling_time.png').exists())

def run_tests(out):
    start=time.perf_counter();suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests)
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    with (out/'tests.txt').open('w',encoding='utf-8') as log:
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    summary=dict(passed=result.wasSuccessful(),tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),elapsed_s=time.perf_counter()-start)
    write_json(out/'tests.json',summary);print(summary,flush=True)
    if not result.wasSuccessful():
        print((out/'tests.txt').read_text(encoding='utf-8'));raise RuntimeError('Validation failed; see tests.txt')
    return summary
