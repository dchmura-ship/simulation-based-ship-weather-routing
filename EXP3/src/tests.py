import unittest,tempfile,copy,math,time,json
from pathlib import Path
import numpy as np
from common import ROOT,read,digest,rng,Lock,atomic,sha
from environment import Grid,ConstantEnvironment,Perturbation,Environment
from model import simulate,thrust,coordinates
from optimize import optimize,METHODS,hv3,representatives,rank_crowd
from analysis_stats import holm,paired_effect
from storage import Store,Progress

def setup():
    c=copy.deepcopy(read(ROOT/'config.json'));c['simulation']['hold_s']=60;c['simulation']['goal_radius_m']=10;c['optimization']['population']=4;c['analysis']['bootstrap']=100
    case={'case_id':'synthetic','start':[15,55],'target':[15,55.01],'epoch':1770000000.,'horizon_s':600,'initial_state':{'speed_through_water_m_s':4.,'heading_used_deg':0.}}
    return c,case,np.tile([0.,.4],(10,1)),ConstantEnvironment()

class Tests(unittest.TestCase):
    def test_compiled_archive_equivalence(self):
        from optimize import nondominated_mask
        c,k,u,e=setup();random=rng('archive-equivalence');values=random.integers(0,10,(100,3)).astype(float)
        rs=[dict(success=True,fuel_kg=a,time_s=b,exposure_s=z) for a,b,z in values]
        ranks,_=rank_crowd(rs,c);np.testing.assert_array_equal(nondominated_mask(values),ranks==0)
    def test_compiled_hypervolume_equivalence(self):
        from optimize import hv3_reference
        random=rng('hv-equivalence')
        for n in [0,1,10,50]:
            values=random.uniform(-.1,1.2,(n,3));self.assertAlmostEqual(hv3(values,[1.1]*3),hv3_reference(values,[1.1]*3),places=12)
    def test_compiled_field_and_grid(self):
        from kernel import sample
        c,k,u,e=setup();e=Environment(read(ROOT/'config.json'))
        case=read(ROOT/'prepared/design_cases.json')[0]
        from model import warm_engine
        warm_engine(case,e,c);axes,grid,constant=e._compiled_grid
        f=Perturbation('compiled-test',case['case_id'],0,7,[.2,.075,.075])
        for fraction in [0,.2,.5,.8,1]:
            ll=np.array(case['start'])+fraction*(np.array(case['target'])-case['start']);t=case['epoch']+fraction*3600
            a,status=e.sample(np.array([t]),np.array([ll[0]]),np.array([ll[1]]),f)
            b,err=sample(t,ll[0],ll[1],axes,grid,constant,f.w,f.phase,f.amp)
            self.assertEqual(status[0],'ok');self.assertEqual(err,0);np.testing.assert_allclose(a[0],b,rtol=1e-12,atol=1e-12)
        _,err=sample(axes[0][0]-1,case['start'][0],case['start'][1],axes,grid,constant,f.w,f.phase,f.amp);self.assertEqual(err,3)
    def test_parallel_scenario_batches(self):
        c,k,u,e=setup();fields=[Perturbation('parallel-test','x',0,i,[.2,.075,.075]) for i in range(8)]
        controls=np.repeat(u[None,:,:],8,axis=0);c['execution']['workers']=1
        serial,_=simulate(controls,k,e,c,field=fields);c['execution']['workers']=4
        parallel,_=simulate(controls,k,e,c,field=fields)
        reverse,_=simulate(controls[::-1],k,e,c,field=fields[::-1])
        first,_=simulate(controls[:3],k,e,c,field=fields[:3]);last,_=simulate(controls[3:],k,e,c,field=fields[3:])
        self.assertEqual(digest(serial),digest(parallel));self.assertEqual(digest(serial),digest(reverse[::-1]));self.assertEqual(digest(serial),digest(first+last))
    def test_dense_arrival_inside_step(self):
        from kernel import arrival,dense
        y=np.zeros(6);y[0]=-2.;q=np.zeros((6,4));q[0,0]=4.
        z,d=arrival(y,q,1.,np.zeros(2),1.);self.assertAlmostEqual(z,.25,places=12)
        self.assertAlmostEqual(np.linalg.norm(dense(y,q,1.,z)[:2]),1.,places=12)
        y[1]=1.01;z,_=arrival(y,q,1.,np.zeros(2),1.);self.assertGreater(z,1.)
        y[1]=.999;z,_=arrival(y,q,1.,np.zeros(2),1.);self.assertLess(z,1.)
    def test_compiled_missing_corner(self):
        from kernel import sample
        axes=(np.array([0.,1.]),)*18
        grid=tuple(np.full((2,2,2),x,dtype=float) for x in [1,0,0,0,1,5])
        grid[0][1,1,1]=np.nan
        args=(axes,grid,False,np.zeros((3,1,3)),np.zeros((3,1)),np.zeros(3))
        _,err=sample(.5,.5,.5,*args);self.assertEqual(err,5)
        out,err=sample(0.,0.,0.,*args);self.assertEqual(err,0);self.assertEqual(out[0],1.)
    def test_previous_failed_trajectories(self):
        c=read(ROOT/'config.json');e=Environment(c)
        for row in read(ROOT/'prepared/numerical_regression.json'):
            rs=[simulate(row['controls'],row['case'],e,c,dt=dt)[0][0] for dt in [30,15,7.5]]
            for a,b in zip(rs,rs[1:]):
                self.assertEqual(a['success'],b['success'])
                self.assertLess(np.linalg.norm(np.array(a['state'][:2])-b['state'][:2]),1.)
                for key in ['fuel_kg','time_s','exposure_s']:self.assertLess(abs(a[key]-b[key])/max(abs(b[key]),1),1e-4)
    def test_zero_nominal(self):
        c,k,u,e=setup();a,_=simulate(u,k,e,c);f=Perturbation('test','x',0,0,[0,0,0]);b,_=simulate(u,k,e,c,field=f);self.assertEqual(digest(a),digest(b))
    def test_field_order_and_batches(self):
        f=Perturbation('test','x',0,3,[.2,.1,.1]);t=np.arange(20)*300+1770000000.;x=np.arange(20)*.001+15;y=np.full(20,55);v=np.ones((20,3));a=f.apply(t,x,y,v)
        np.testing.assert_array_equal(a,f.apply(t[::-1],x[::-1],y[::-1],v[::-1])[::-1]);np.testing.assert_array_equal(a,np.concatenate([f.apply(t[:7],x[:7],y[:7],v[:7]),f.apply(t[7:],x[7:],y[7:],v[7:])]))
        self.assertTrue(np.all(a[:,0]>=0))
    def test_seed_namespaces(self):
        np.testing.assert_array_equal(rng('a',1).normal(size=10),rng('a',1).normal(size=10));self.assertFalse(np.array_equal(rng('a',1).normal(size=10),rng('b',1).normal(size=10)))
    def test_interpolation_and_boundary(self):
        axes=[np.array([0,3600]),np.array([54,56]),np.array([14,16])];a,b,c=np.meshgrid(*axes,indexing='ij');g=Grid(axes,a+2*b+3*c)
        v,s=g.sample([[1800,55,15],[3601,55,15]]);self.assertAlmostEqual(v[0],1955);self.assertEqual(s[1],'outside_time');self.assertTrue(np.isnan(v[1]))
        with self.assertRaises(ValueError):Grid([[1,1],[1,2],[1,2]],np.zeros((2,2,2)))
    def test_missing_not_zero(self):
        g=Grid([[0,1]]*3,np.full((2,2,2),np.nan));v,s=g.sample([[.5,.5,.5]]);self.assertEqual(s[0],'missing_data');self.assertTrue(np.isnan(v[0]))
    def test_multichannel_interpolation(self):
        a=np.arange(8,dtype=np.float32).reshape(2,2,2);v=np.stack([a,a*2],axis=-1);q=[[.2,.3,.4],[1,1,1]]
        got,status=Grid([[0,1]]*3,v).sample(q);x,_=Grid([[0,1]]*3,a).sample(q);np.testing.assert_array_equal(got,np.column_stack([x,2*x]));self.assertTrue(np.all(status=='ok'))
        v[1,1,1,1]=np.nan;got,status=Grid([[0,1]]*3,v).sample(q);self.assertTrue(np.all(status=='missing_data'))
    def test_periodic_angles(self):
        axes=[[0,3600],[54,56],[14,16]];angles=np.broadcast_to(np.deg2rad(np.array([359,1]))[:,None,None],(2,2,2))
        env=Environment.__new__(Environment);env.combined=None;env.fields={}
        for name,value in [('VHM0',np.ones((2,2,2))),('uo',np.zeros((2,2,2))),('vo',np.zeros((2,2,2))),('VTM10',np.full((2,2,2),5)),('dir_sin',np.sin(angles)),('dir_cos',np.cos(angles))]:env.fields[name]=Grid(axes,value)
        values,status=env.sample(np.array([1800]),np.array([15]),np.array([55]));angle=np.rad2deg(values[0,3])%360
        self.assertLess(min(angle,360-angle),1e-10);self.assertEqual(status[0],'ok')
    def test_power_thrust_energy(self):
        c,k,u,e=setup();m=c['model'];v=np.array([0.,.001,4.,10.]);p=np.full(4,800000.)
        T=thrust(p,v,m);self.assertTrue(np.isfinite(T).all());self.assertTrue(np.all(T*v<=m['eta']*p*(1+1e-10)));np.testing.assert_array_equal(thrust(p*0,v,m),v*0)
        r,_=simulate(u,k,e,c);r=r[0];self.assertAlmostEqual(r['shaft_energy_mj'],.4*m['max_shaft_w']*r['time_s']/1e6)
        self.assertAlmostEqual(r['fuel_kg'],(.4*m['max_shaft_w']/1000+m['hotel_kw'])*r['time_s']/3600*m['sfoc_kg_kwh'])
    def test_zero_power_no_clip(self):
        c,k,u,e=setup();k['target']=[16,56];u[:,1]=0;r,_=simulate(u,k,e,c);self.assertLess(r[0]['state'][2],4);self.assertGreaterEqual(r[0]['state'][2],0)
        k['initial_state']['speed_through_water_m_s']=0;r,_=simulate(u,k,ConstantEnvironment(h=0),c);self.assertEqual(r[0]['state'][2],0)
        r,_=simulate(u,k,e,c);self.assertEqual(r[0]['reason'],'reverse_motion_outside_model')
    def test_rudder_and_no_goal_feedback(self):
        c,k,u,e=setup();k['target']=[16,56];u[:,0]=.01;a,_=simulate(u,k,e,c);k['target']=[14,56];b,_=simulate(u,k,e,c);self.assertEqual(a[0]['state'],b[0]['state']);self.assertGreater(a[0]['state'][4],0)
    def test_limits(self):
        c,k,u,e=setup();u[:,1]=1.1;r,_=simulate(u,k,e,c);self.assertEqual(r[0]['reason'],'power_limit');self.assertEqual(r[0]['time_s'],0)
        u[:,1]=.5;u[:,0]=1;r,_=simulate(u,k,e,c);self.assertEqual(r[0]['reason'],'rudder_limit')
    def test_arrival_partial(self):
        c,k,u,e=setup();a,tr=simulate(u,k,e,c,trace=True);self.assertTrue(a[0]['success']);self.assertAlmostEqual(a[0]['final_distance_m'],10,places=6);self.assertNotAlmostEqual(a[0]['time_s']%30,0)
        k['target']=k['start'];r,_=simulate(u,k,e,c);self.assertEqual(r[0]['time_s'],0);self.assertEqual(r[0]['fuel_kg'],0)
    def test_same_schedule_convergence(self):
        c,k,u,e=setup();a,_=simulate(u,k,e,c,dt=30);b,_=simulate(u,k,e,c,dt=15);self.assertLess(abs(a[0]['time_s']-b[0]['time_s']),1);self.assertEqual(len(u),10)
    def test_analytic_steady_voyage(self):
        c,k,u,e=setup();m=c['model'];e=ConstantEnvironment(h=0,u=0,v=.2);v=6.;k['initial_state']['speed_through_water_m_s']=v
        T=m['drag_n_s2_m2']*v*v;induced=(np.sqrt(v*v+2*T/(m['rho']*m['disk_area_m2']))-v)/2
        P=T*(v+induced)/m['eta'];u[:,1]=P/m['max_shaft_w'];_,target=coordinates(k)
        r,_=simulate(u,k,e,c);expected=(np.linalg.norm(target)-c['simulation']['goal_radius_m'])/(v+.2)
        self.assertAlmostEqual(r[0]['time_s'],expected,places=8);self.assertAlmostEqual(r[0]['state'][2],v,places=10)
    def test_three_step_convergence(self):
        c,k,u,e=setup();k['target']=[16,56];u[:,0]=.003
        states=[np.array(simulate(u,k,e,c,dt=dt)[0][0]['state'][:2]) for dt in [30,15,7.5]]
        coarse=np.linalg.norm(states[0]-states[2]);fine=np.linalg.norm(states[1]-states[2]);self.assertLess(fine,coarse*.5)
    def test_batch_sequential(self):
        c,k,u,e=setup();v=u.copy();v[:,0]=.001;a,_=simulate(np.stack([u,v]),k,e,c);b=[simulate(z,k,e,c)[0][0] for z in [u,v]];self.assertEqual(digest(a),digest(b))
    def test_budgets_and_method_order(self):
        c,k,u,e=setup();k['horizon_s']=120;k['target']=[16,56];logs=[]
        a={m:optimize(m,k,e,c,13,1,logger=logs.append) for m in METHODS}
        b={m:optimize(m,k,e,c,13,1) for m in reversed(METHODS)}
        for m in METHODS:
            self.assertEqual(a[m]['calls'],13);self.assertEqual(sum(a[m]['phase_calls'].values()),13);self.assertEqual(a[m]['fallback_controls'],b[m]['fallback_controls'])
        self.assertEqual(len(logs),39);self.assertIn('aco_seed',a['seeded_nsga2']['phase_calls'])
    def test_seed_archive_scope(self):
        c,k,u,e=setup();k['horizon_s']=120;k['target']=k['start']
        result=optimize('seeded_nsga2',k,e,c,13,7)
        self.assertEqual(result['phase_calls']['aco_seed'],4)
        self.assertEqual(len(result['results']),result['phase_calls']['nsga2'])
    def test_representative_and_hv(self):
        c,k,u,e=setup();rs=[dict(success=True,fuel_kg=1,time_s=10,exposure_s=1),dict(success=True,fuel_kg=10,time_s=1,exposure_s=1)];c['analysis']['normalization']=[10]*3
        out=representatives([u,u*0],rs,c,'random_nsga2');self.assertEqual(out['fuel'],0);self.assertEqual(out['time'],1);self.assertAlmostEqual(hv3([[.5,.5,.5]],[1,1,1]),.125);self.assertEqual(hv3([], [1]*3),0)
    def test_statistics(self):
        np.testing.assert_allclose(holm([.01,.04,.03]),[.03,.06,.06]);r=paired_effect([1,1,1],['a','a','b'],'test',100);self.assertEqual(r['effect'],1);self.assertEqual(r['ci95'],[1,1]);self.assertEqual(r['p'],.25)
        r=paired_effect([],[],'test',100);self.assertEqual(r['n_cases'],0);self.assertIsNone(r['effect'])
    def test_restart_integrity_no_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp,'a');s.put('done','x',{'a':1},7,.1,.05);s.close();s=Store(tmp,'a');self.assertEqual(s.get('done'),{'a':1});self.assertEqual(s.summary()['x']['calls'],7);s.close()
            with self.assertRaises(RuntimeError):Store(tmp,'changed')
    def test_checkpoint_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Store(tmp,'a');s.put('done','x',{'a':1},7,.1,.05);s.db.execute("UPDATE tasks SET payload='{}' WHERE key='done'");s.db.commit()
            with self.assertRaises(RuntimeError):s.get('done')
            s.close()
    def test_process_interrupt_resume(self):
        import subprocess,sys
        with tempfile.TemporaryDirectory() as tmp:
            script="import sys,time;sys.path.insert(0,"+repr(str(ROOT))+");from storage import Store; s=Store("+repr(tmp)+",'probe');s.put('finished','probe',{'ok':True},3,1,.2);print('committed',flush=True);time.sleep(60)"
            proc=subprocess.Popen([sys.executable,'-u','-c',script],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                self.assertEqual(proc.stdout.readline().strip(),'committed');proc.terminate();proc.wait(timeout=10)
                s=Store(tmp,'probe');self.assertEqual(s.get('finished'),{'ok':True});self.assertEqual(s.summary()['probe']['calls'],3);s.close()
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                proc.stdout.close();proc.stderr.close()
    def test_case_not_scenario_weighting(self):
        from analysis_stats import analyze
        c,k,u,e=setup();c['analysis']['bootstrap']=20;raw=[]
        for case,n,diff in [('a',2,1),('b',8,9)]:
            for scenario in range(n):
                for method,cost in [('random_nsga2',10+diff),('aco',10)]:
                    raw.append(dict(case_id=case,date=case,method=method,preference='balanced',restart=0,level='low',scenario=scenario,success=True,fuel_kg=cost,time_s=cost,exposure_s=cost,reason='arrived',final_distance_m=10,min_distance_m=10))
        with tempfile.TemporaryDirectory() as tmp:
            analyze(raw,Path(tmp),c,[]);rows=read(Path(tmp)/'statistics_balanced.json');self.assertEqual(len(rows),36)
            effect=next(x for x in rows if x['method_a']=='random_nsga2' and x['method_b']=='aco' and x['metric']=='fuel_kg' and x['level']=='low');self.assertEqual(effect['effect'],5);self.assertEqual(effect['n_cases'],2)
    def test_all_infeasible_analysis(self):
        from analysis_stats import analyze
        c,k,u,e=setup();c['analysis']['bootstrap']=20;raw=[]
        for method in METHODS:
            for level in ['zero','low','medium','high']:
                raw.append(dict(case_id='a',date='day',method=method,preference='balanced',restart=0,level=level,scenario=0,success=False,fuel_kg=None,time_s=None,exposure_s=None,reason='no_nominal_solution',final_distance_m=None,min_distance_m=None))
        with tempfile.TemporaryDirectory() as tmp:
            analyze(raw,Path(tmp),c,[]);rows=read(Path(tmp)/'statistics_balanced.json');self.assertEqual(len(rows),36)
            for row in rows:
                if row['metric']!='success':self.assertIsNone(row['effect']);self.assertEqual(row['n_cases'],0)
    def test_wave_reference_force(self):
        from model import wave_resistance
        c,k,u,e=setup();k['target']=[16,56];a,_=simulate(u,k,e,c);b,_=simulate(u,k,ConstantEnvironment(h=2),c)
        self.assertLess(b[0]['state'][2],a[0]['state'][2]);self.assertAlmostEqual(b[0]['exposure_s'],4*a[0]['exposure_s'])
        vals=np.array([[2,0,0,0,5],[2,0,0,np.pi,5]])
        force=wave_resistance(np.zeros(2),vals,c['model']);self.assertGreater(force[0],0);self.assertEqual(force[1],0)
    def test_infeasible_dominance(self):
        c,k,u,e=setup();a=dict(success=True,fuel_kg=100,time_s=100,exposure_s=100,reason='arrived',min_distance_m=10);b=dict(a,success=False,fuel_kg=0,time_s=0,exposure_s=0,reason='horizon',min_distance_m=11)
        ranks,_=rank_crowd([a,b],c);self.assertEqual(ranks.tolist(),[0,1])
    def test_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            with Lock(Path(tmp)/'lock'):
                with self.assertRaises(RuntimeError):
                    with Lock(Path(tmp)/'lock'):pass
            with Lock(Path(tmp)/'lock'):pass
    def test_progress_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Progress(tmp,{'x':2},{'x':3},60);p.update({'x':{'tasks':1,'calls':7,'seconds':2,'cpu_s':1}},phase='x');p.close();a=read(Path(tmp)/'progress.json')
            p=Progress(tmp,{'x':2},{'x':3},60);p.update({'x':{'tasks':1,'calls':7,'seconds':2,'cpu_s':1}},phase='x');p.close();b=read(Path(tmp)/'progress.json')
            self.assertEqual(b['completed_simulator_calls'],7);self.assertEqual(b['percent'],50);self.assertGreaterEqual(b['active_total_s'],a['active_total_s']);self.assertEqual(b['first_epoch'],a['first_epoch'])

def run():
    out=ROOT/'validation';out.mkdir(exist_ok=True)
    with open(out/'tests.txt','w',encoding='utf8') as f:r=unittest.TextTestRunner(stream=f,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    atomic(out/'tests.json',{'run':r.testsRun,'failures':len(r.failures),'errors':len(r.errors),'passed':r.wasSuccessful(),'code_files':{p.name:sha(p) for p in ROOT.glob('*.py')},'details':[(str(t),s) for t,s in r.failures+r.errors]});print((out/'tests.txt').read_text(encoding='utf8'));return r.wasSuccessful()
