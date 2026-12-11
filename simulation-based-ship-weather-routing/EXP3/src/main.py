"""CLI and double-click entry point. Full runs are never invoked by pilot/test."""
import argparse,datetime,time,math,sys,uuid,copy,csv
from pathlib import Path
import numpy as np
from common import ROOT,read,atomic,dumps,digest,source_fingerprint,Lock,validate_config
from environment import Environment,Perturbation
from model import simulate
from optimize import METHODS,optimize,objectives
from storage import Store,Progress

def task(store,key,phase,fn,progress,**context):
    result=store.get(key)
    if result is not None:return result
    progress.inflight_calls=0;progress.update(store.summary(),phase=phase,**{k:context.get(k) for k in ['case','method','restart','level','scenario']})
    start=time.perf_counter();cpu=time.process_time();payload,calls=fn()
    store.put(key,phase,payload,calls,time.perf_counter()-start,time.process_time()-cpu)
    progress.inflight_calls=0;progress.update(store.summary());return payload

def run(mode,config,runpath=None):
    run_start=time.time();run_clock=time.perf_counter();run_cpu=time.process_time()
    pilot=mode=='pilot';cases=read(ROOT/'prepared'/('design_cases.json' if pilot else 'cases.json'))
    restarts=config['pilot']['restarts'] if pilot else config['optimization']['restarts'];budget=config['pilot']['budget'] if pilot else config['optimization']['budget']
    scenarios=config['pilot']['mc_scenarios'] if pilot else config['monte_carlo']['scenarios']
    if not pilot:
        readiness=read(ROOT/'readiness.json') if (ROOT/'readiness.json').exists() else {}
        if not readiness.get('ready'):raise RuntimeError('Pelna seria wstrzymana: patrz readiness.json i PILOT_REPORT.md. Nie ma zgody technicznej walidatora.')
        if readiness.get('configuration')!=digest(config):raise RuntimeError('Konfiguracja zmieniona po walidacji.')
        if readiness.get('fingerprint')!=source_fingerprint(config)['fingerprint']:raise RuntimeError('Kod lub dane zmienione po walidacji; wymagane ponowne testy i dopuszczenie.')
    root=Path(runpath) if runpath else ROOT/'runs'/('pilot_'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') if pilot else 'full')
    root=root.resolve()
    root.mkdir(parents=True,exist_ok=True)
    with Lock(ROOT/'.execution.lock'):
        provenance=source_fingerprint(config);store=Store(root,provenance['fingerprint']);atomic(root/'provenance.json',provenance);atomic(root/'config.json',config)
        # Upper-bound allocation (9 unique representatives, including scalar ACO).
        n=len(cases)*len(restarts);plan={'prepare':1,'optimization':3*n,'mc':9*n*(1+3*scenarios),'diagnostics':9*n,'report':1}
        calibration=read(ROOT/'validation/timing.json') if (ROOT/'validation/timing.json').exists() else {}
        baseline={'prepare':4,'optimization':budget*.06,'mc':1.5,'diagnostics':5,'report':120};baseline.update(calibration)
        progress=Progress(root,plan,baseline,config['execution']['heartbeat_s']);progress.update(store.summary(),phase='prepare')
        progress.start=run_start
        progress.session_cpu=run_cpu
        progress.workers=config['execution']['workers']
        if not (root/'progress.json').exists():progress.first=run_start
        completed_journals={o.get('journal') for _,o in store.rows('optimization')}
        lost=0
        for journal in (root/'evaluations').glob('*.jsonl'):
            if str(journal) not in completed_journals:
                with journal.open(encoding='utf8') as f:lost+=sum(1 for line in f if line.strip())
        progress.lost_calls=lost
        try:
            env=Environment(config)
            from model import warm_engine
            warm_engine(cases[0],env,config)
            if store.get('prepare') is None:store.put('prepare','prepare',{'loaded':True},0,time.perf_counter()-run_clock,time.process_time()-run_cpu)
            progress.update(store.summary())
            frozen=[];nominal=[]
            for case in cases:
                for restart in restarts:
                    for method in METHODS:
                        key=f"opt/{case['case_id']}/{restart}/{method}"
                        def fit():
                            journal=root/'evaluations';journal.mkdir(exist_ok=True)
                            name=journal/(key.replace('/','_')+'_'+uuid.uuid4().hex+'.jsonl')
                            with open(name,'w',encoding='utf8',buffering=1) as f:
                                def log(row):f.write(dumps(row)+'\n')
                                def hb(c):progress.inflight_calls=c
                                r=optimize(method,case,env,config,budget,restart,'design-optimization-v2' if pilot else 'optimization-v2',logger=log,heartbeat=hb)
                            r['journal']=str(name);return r,r['calls']
                        result=task(store,key,'optimization',fit,progress,case=case['case_id'],method=method,restart=restart,level=None,scenario=None)
                        nominal.append(dict(case_id=case['case_id'],date=case['departure_date_utc'],method=method,restart=restart,hv=result['hv']))
                        frozen.append((case,restart,method,result))
            # Barrier: all nominal decisions and representative rules frozen before test MC.
            atomic(root/'nominal_frozen.json',{'hash':digest([(c['case_id'],r,m,o) for c,r,m,o in frozen]),'nominal':nominal})
            actual_mc=0;actual_diag=0
            for case,restart,method,o in frozen:
                ids=set(o['representatives'].values());actual_mc+=max(1,len(ids))*(1+3*scenarios);actual_diag+=len(ids)
            plan['mc']=actual_mc;plan['diagnostics']=actual_diag
            raw=[]
            for case,restart,method,o in frozen:
                groups={}
                for pref,idx in o['representatives'].items():groups.setdefault(idx,[]).append(pref)
                if not groups:groups={None:list(config['analysis']['weights'])}
                for idx,prefs in groups.items():
                    controls=o['controls'][idx] if idx is not None else None
                    seq=digest(controls)[:16]
                    if controls is not None:
                        def diagnostic():
                            a,tr=simulate(controls,case,env,config,trace=True);b,_=simulate(controls,case,env,config,dt=config['simulation']['verification_dt_s'])
                            rel=np.abs(objectives(a[0])-objectives(b[0]))/np.maximum(np.abs(objectives(b[0])),1)
                            sensitivity=[]
                            for parameter in ['nomoto_T_s','nomoto_K_s_inv','drag_n_s2_m2','beam_m','bow_waterline_m']:
                                for factor in [.75,1.25]:
                                    variant=copy.deepcopy(config);variant['model'][parameter]*=factor
                                    sr,_=simulate(controls,case,env,variant)
                                    sensitivity.append(dict(sr[0],parameter=parameter,factor=factor))
                            quantization=[]
                            for resolution in ['aco_grid','aco_grid_with_midpoints']:
                                q=np.asarray(controls).copy()
                                grids=[np.deg2rad(config['optimization']['aco_rudder_deg']),np.asarray(config['optimization']['aco_power'])]
                                for j,g in enumerate(grids):
                                    if resolution=='aco_grid_with_midpoints':g=np.sort(np.r_[g,(g[:-1]+g[1:])/2])
                                    q[:,j]=g[np.abs(q[:,j,None]-g[None,:]).argmin(axis=1)]
                                qr,_=simulate(q,case,env,config)
                                quantization.append(dict(qr[0],resolution=resolution,delta_completed_fuel_kg=qr[0]['fuel_kg']-a[0]['fuel_kg'] if qr[0]['success'] and a[0]['success'] else None))
                            return {'coarse':a[0],'fine':b[0],'relative':rel.tolist(),'endpoint_difference_m':float(np.linalg.norm(np.array(a[0]['state'][:2])-b[0]['state'][:2])),'trace':tr,'controls':controls,'case':case,'method':method,'restart':restart,'prefs':prefs,'sensitivity':sensitivity,'quantization':quantization},14
                        task(store,f"diag/{case['case_id']}/{restart}/{method}/{seq}",'diagnostics',diagnostic,progress,case=case['case_id'],method=method,restart=restart,level='nominal')
                    for level,amp in config['monte_carlo']['levels'].items():
                        jobs=[(scenario,f"mc/{case['case_id']}/{restart}/{method}/{seq}/{level}/{scenario}") for scenario in range(1 if level=='zero' else scenarios)]
                        pending=[(scenario,key) for scenario,key in jobs if store.get(key) is None]
                        size=config['execution']['mc_batch_size']
                        for offset in range(0,len(pending),size):
                            batch=pending[offset:offset+size]
                            progress.update(store.summary(),phase='mc',case=case['case_id'],method=method,restart=restart,level=level,scenario=batch[0][0])
                            started=time.perf_counter();cpu=time.process_time()
                            if controls is None:
                                results=[{'success':False,'reason':'no_nominal_solution','fuel_kg':None,'time_s':None,'exposure_s':None,'final_distance_m':None,'min_distance_m':None} for _ in batch]
                            else:
                                fields=[Perturbation('design-environment-v2' if pilot else config['monte_carlo']['namespace'],case['case_id'],restart,scenario,amp,config['monte_carlo']['modes']) for scenario,_ in batch]
                                results,_=simulate(np.repeat(np.asarray(controls)[None,:,:],len(batch),axis=0),case,env,config,field=fields)
                            seconds=time.perf_counter()-started;used_cpu=time.process_time()-cpu
                            for (scenario,key),r in zip(batch,results):
                                if controls is not None and level=='zero' and digest(r)!=digest(o['results'][idx]):raise AssertionError('Zero != nominal')
                                store.put(key,'mc',r,0 if controls is None else 1,seconds/len(batch),used_cpu/len(batch))
                            progress.update(store.summary())
                        for scenario,key in jobs:
                            r=store.get(key)
                            for pref in prefs:
                                raw.append(dict(r,case_id=case['case_id'],date=case['departure_date_utc'],method=method,restart=restart,preference=pref,level=level,scenario=scenario,sequence_id=seq,realization_id=digest([('design-environment-v2' if pilot else config['monte_carlo']['namespace']),case['case_id'],restart,scenario,level]),is_scalar_alias=(method=='aco')))
            def report():
                from reporting import make_report
                make_report(root,raw,nominal,store,config,env)
                return {'report':'REPORT.md'},0
            task(store,'report','report',report,progress)
            progress.update(store.summary(),phase='complete',case=None,method=None,restart=None,level=None,scenario=None)
        finally:
            progress.update(store.summary());progress.close();store.close()
    print('Zakonczono:',root,flush=True)
    from reporting import finalize_timing
    finalize_timing(root)
    return root

def budget_design(config):
    """Predeclared increasing nominal-only budget schedule; never reads test MC."""
    env=Environment(config);cases=read(ROOT/'prepared/design_cases.json');out=ROOT/'validation/budget_design';out.mkdir(parents=True,exist_ok=True);rows=[]
    for case in cases:
        for method in METHODS:
            for budget in config['optimization']['budget_candidates']:
                path=out/f"{case['case_id']}_{method}_{budget}.json"
                if path.exists(): r=read(path)
                else:
                    start=time.perf_counter();print('DESIGN',case['case_id'],method,budget,flush=True)
                    last=[time.time()]
                    def hb(n):
                        if time.time()-last[0]>=15:print('DESIGN evaluations',n,'/',budget,flush=True);last[0]=time.time()
                    with path.with_suffix('.jsonl').open('w',encoding='utf8',buffering=1) as journal:
                        r=optimize(method,case,env,config,budget,201,'budget-design-v2',heartbeat=hb,logger=lambda row:journal.write(dumps(row)+'\n'))
                    r['wall_s']=time.perf_counter()-start;atomic(path,r)
                score=min([float(np.mean(objectives(x)/config['analysis']['normalization'])) for x in r['results']],default=None)
                rows.append(dict(case_id=case['case_id'],method=method,budget=budget,feasible=bool(r['results']),score=score,hv=r['hv'],wall_s=r['wall_s'],calls=r['calls']))
    decisions=[];candidates=config['optimization']['budget_candidates']
    for case in cases:
        for method in METHODS:
            a,b=[next(x for x in rows if x['case_id']==case['case_id'] and x['method']==method and x['budget']==bud) for bud in candidates[-2:]]
            stable=a['feasible'] and b['feasible'] and abs(a['score']-b['score'])/max(abs(b['score']),1e-9)<=config['optimization']['budget_plateau_rtol']
            decisions.append(dict(case_id=case['case_id'],method=method,plateau=stable))
    atomic(ROOT/'validation/budget_design.json',dict(rows=rows,decisions=decisions,budget=candidates[-1],accepted=all(x['plateau'] for x in decisions),rule='All methods/cases feasible at last two budgets and balanced score change <=5%; otherwise budget not certified. No test MC inspected.'))

def cli():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['audit','test','pilot','design','full','report']);p.add_argument('--run');args=p.parse_args();config=read(ROOT/'config.json')
    validate_config(config)
    if args.mode=='audit':
        import audit;audit.run(config)
    elif args.mode=='test':
        import tests;sys.exit(0 if tests.run() else 1)
    elif args.mode=='design':
        with Lock(ROOT/'.execution.lock'):budget_design(config)
    elif args.mode=='report':raise SystemExit('Report is automatically checkpointed at end of pilot/full. Resume the corresponding mode with --run.')
    else:run(args.mode,config,args.run)

if __name__=='__main__':cli()
