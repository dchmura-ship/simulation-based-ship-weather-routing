"""Full experiment with run-level resume; no generation checkpoints."""
import argparse,datetime,hashlib,itertools,json,os,platform,sys,time
from pathlib import Path
from collections import Counter
import msvcrt
import numpy as np
import pandas as pd
import model as m
from pymoo.core.callback import Callback
from scipy.stats import friedmanchisquare,wilcoxon

ROOT=Path(__file__).resolve().parent

def save_json(path,value):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8')
    os.replace(tmp,path)

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def statistics(frame,out,expected_runs):
    metrics=['hv3d','final_distance_m','fuel','time_s','exposure']
    tests=[]; pairs=[]
    for metric in metrics:
        data=frame if metric in ['hv3d','final_distance_m'] else frame[frame.successful_run]
        pivot=data.pivot(index='seed',columns='scenario',values=metric).reindex(columns=m.SCENARIOS).dropna()
        if len(pivot)<2: continue
        arr=pivot.to_numpy()
        identical=bool(np.all(arr==arr[:,0:1]))
        stat,p=(0.,1.) if identical else friedmanchisquare(*[pivot[s].values for s in m.SCENARIOS])
        tests.append(dict(metric=metric,paired_seeds=len(pivot),statistic=float(stat),p_value=float(p),complete_series=len(frame)==expected_runs))
        local=[]
        for a,b in itertools.combinations(m.SCENARIOS,2):
            delta=(pivot[a]-pivot[b]).values
            w,pv=(0.,1.) if np.all(delta==0) else wilcoxon(delta)
            local.append(dict(metric=metric,a=a,b=b,paired_seeds=len(pivot),statistic=float(w),p_raw=float(pv),median_difference=float(np.median(delta))))
        order=sorted(range(len(local)),key=lambda i:local[i]['p_raw']); prev=0.
        for rank,i in enumerate(order):
            prev=max(prev,min(1.,(len(local)-rank)*local[i]['p_raw']));local[i]['p_holm_within_metric']=prev
        pairs.extend(local)
    pd.DataFrame(tests).to_csv(out/'friedman.csv',index=False)
    pd.DataFrame(pairs).to_csv(out/'wilcoxon_holm.csv',index=False)

def aggregate(out,config):
    rows=[json.loads(p.read_text()) for p in sorted((out/'runs').glob('*/done.json'))]
    if not rows: return
    save_json(out/'results.json',rows)
    flat=pd.DataFrame([dict(scenario=r['scenario'],seed=r['seed'],successful_run=r['successful_run'],hv3d=r['hv3d'],hv3d_15s_replayed_front=r['hv3d_15s_replayed_front'],fuel=r['F'][0],time_s=r['F'][1],exposure=r['F'][2],co2=r['co2'],final_distance_m=r['final_distance_m'],minimum_distance_m=r['minimum_distance_m'],reason=r['reason'],horizon_fraction=r['horizon_fraction'],capped_time_fraction=r['capped_time_fraction'],evaluations=r['evaluations'],optimization_seconds=r['optimization_seconds']) for r in rows])
    flat.to_csv(out/'results.csv',index=False)
    summary=flat.groupby('scenario').agg(completed_runs=('successful_run','size'),successful_runs=('successful_run','sum'),success_rate=('successful_run','mean'),hv3d_mean=('hv3d','mean'),hv3d_std=('hv3d','std'),mean_final_distance_m=('final_distance_m','mean'))
    summary=summary.join(flat[flat.successful_run].groupby('scenario').agg(fuel_mean_success_only=('fuel','mean'),time_s_mean_success_only=('time_s','mean'),exposure_mean_success_only=('exposure','mean')))
    summary.to_csv(out/'summary.csv')
    # Include only fully finalized runs in the aggregate verification table.
    checks=[pd.read_csv(out/'runs'/f"{r['scenario']}_{r['seed']}"/'verification_15s.csv') for r in rows]
    pd.concat(checks,ignore_index=True).to_csv(out/'verification_15s.csv',index=False)
    save_json(out/'progress.json',dict(completed_runs=len(rows),planned_runs=config['planned_runs'],complete=len(rows)==config['planned_runs']))
    if len(rows)==config['planned_runs']: statistics(flat,out,config['planned_runs'])

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--smoke',action='store_true');ap.add_argument('--resume',type=Path); args=ap.parse_args()
    # OS lock releases automatically even if the process is killed.
    with (ROOT/'runner.lock').open('a+b') as lock:
        lock.seek(0,2)
        if lock.tell()==0: lock.write(b'0');lock.flush()
        lock.seek(0)
        try: msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError: raise RuntimeError('Inna seria w tym katalogu juz dziala. Nie uruchamiaj drugiej kopii.')
        execute(args)

def execute(args):
    pop,gens,seeds=(8,2,[42]) if args.smoke else (60,40,list(range(42,72)))
    case=json.loads((ROOT/'case.json').read_text())
    if not case.get('qualified') or not case.get('timezone_confirmed'): raise ValueError('Unqualified case')
    fingerprints={f:sha(ROOT/f) for f in ['model.py','run_full.py','case.json','audit.py','plot_results.py','bootstrap.py','selected_ais.csv']}
    config=dict(version='full_1',smoke=args.smoke,population=pop,generations=gens,seeds=seeds,scenarios=m.SCENARIOS,planned_runs=3*len(seeds),evaluations_per_run=pop*gens,integration_dt=30,verification_dt=15,control_interval_s=1800,heading_update_interval_s=1800,control_steps=40,horizon_s=72000,arrival_radius_m=2000,reference=[1.1]*3,normalization=[72000,72000,40*(case['max_wave']**2+.05*15**2)],sha256=fingerprints,environment_sha256={k:sha(Path(v)) for k,v in m.FILES.items()},python=sys.version,platform=platform.platform())
    import scipy,pymoo,xarray,netCDF4
    config['dependencies']={name:mod.__version__ for name,mod in [('numpy',np),('pandas',pd),('scipy',scipy),('pymoo',pymoo),('xarray',xarray),('netCDF4',netCDF4)]}
    pointer=ROOT/'active_full_run.json'
    if args.resume: out=args.resume.resolve()
    elif not args.smoke and pointer.exists():
        prior=Path(json.loads(pointer.read_text())['output'])
        out=prior if not (prior/'COMPLETE.json').exists() else None
    else: out=None
    if out is None:
        out=ROOT/(('smoke_' if args.smoke else 'pelny_')+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
        out.mkdir();(out/'runs').mkdir();save_json(out/'config.json',config)
        if not args.smoke: save_json(pointer,dict(output=str(out)))
    else:
        if json.loads((out/'config.json').read_text())!=config: raise ValueError('Konfiguracja, kod, srodowisko lub dane zmienily sie. Nie mozna mieszac wynikow przy wznowieniu.')
    def log(message):
        print(message,flush=True)
        with (out/'run.log').open('a',encoding='utf-8') as f: f.write(datetime.datetime.now().isoformat(timespec='seconds')+' '+message+'\n')
    log(f'Wyniki: {out}')
    log(f'{config["planned_runs"]} uruchomien; populacja {pop}, generacje {gens}, {pop*gens} ocen/uruchomienie.')
    env=m.Environment(); points=np.asarray(case['coverage_positions']); epoch=pd.Timestamp(case['start_utc']).timestamp()
    for offset in range(0,72001,1800): env.sample_many(np.column_stack((np.full(len(points),epoch+offset),points[:,1],points[:,0])))
    scale=np.array(config['normalization']); completed=0
    for scenario in m.SCENARIOS:
        for seed in seeds:
            folder=out/'runs'/f'{scenario}_{seed}';folder.mkdir(exist_ok=True)
            if (folder/'done.json').exists():
                completed+=1;log(f'Pominieto ukonczony {scenario}, seed {seed} ({completed}/{config["planned_runs"]}).');continue
            m.INTEGRATION_DT=30.; checkpoint=folder/'optimized.npz'
            if checkpoint.exists():
                with np.load(checkpoint) as a:
                    controls=a['X'].copy(); saved_f=a['F'].copy(); seconds=float(a['seconds']); evaluations=int(a['evaluations']); reasons=json.loads(str(a['reasons'].item()))
                log(f'Wznowienie kontroli i zapisu: {scenario}, seed {seed}.')
            else:
                counter=Counter()
                class Problem(m.ElementwiseProblem):
                    def __init__(self): super().__init__(n_var=80,n_obj=3,n_ieq_constr=2,xl=np.tile([-.45,.05],40),xu=np.tile([.45,1.],40))
                    def _evaluate(self,x,out,*a,**kw):
                        r=m.simulate(x,scenario,case,env);out['F']=r['F'];out['G']=r['G'];counter.update([r['reason'] or 'feasible'])
                class Progress(Callback):
                    def notify(self,algorithm):
                        log(f'{scenario} seed={seed} generacja={algorithm.n_gen}/{gens}, oceny={algorithm.evaluator.n_eval}')
                log(f'START {scenario}, seed {seed} ({completed+1}/{config["planned_runs"]})')
                t0=time.perf_counter(); result=m.minimize(Problem(),m.NSGA2(pop_size=pop),('n_gen',gens),seed=seed,callback=Progress(),verbose=False)
                seconds=time.perf_counter()-t0; controls=result.pop.get('X');saved_f=result.pop.get('F');evaluations=int(result.algorithm.evaluator.n_eval);reasons=dict(counter)
                assert evaluations==pop*gens
                with (folder/'optimized.tmp').open('wb') as f: np.savez_compressed(f,X=controls,F=saved_f,G=result.pop.get('G'),seconds=seconds,evaluations=evaluations,reasons=json.dumps(reasons))
                os.replace(folder/'optimized.tmp',checkpoint)
            evaluated=[m.simulate(x,scenario,case,env) for x in controls]
            np.testing.assert_allclose(np.array([r['F'] for r in evaluated]),saved_f,rtol=1e-10,atol=1e-8)
            valid_indices=np.array([i for i,r in enumerate(evaluated) if r['feasible']],dtype=int)
            valid=np.array([evaluated[i]['F'] for i in valid_indices]).reshape(-1,3)
            front_indices=valid_indices[m.NonDominatedSorting().do(valid,only_non_dominated_front=True)] if len(valid) else np.array([],dtype=int)
            front=np.array([evaluated[i]['F'] for i in front_indices]).reshape(-1,3)
            pd.DataFrame(front,columns=['fuel','time_s','exposure']).to_csv(folder/'front_30s.csv',index=False)
            hv=float(m.HV(ref_point=np.ones(3)*1.1)(front/scale)) if len(front) else 0.
            best_index=min(range(len(evaluated)),key=lambda i:(not evaluated[i]['feasible'],evaluated[i]['F'][0] if evaluated[i]['feasible'] else evaluated[i]['final_distance_m']))
            best=evaluated[best_index]; checks=[]; checked_front=[]
            m.INTEGRATION_DT=15.
            for i in sorted(set(front_indices.tolist()+[best_index])):
                z=m.simulate(controls[i],scenario,case,env);b=evaluated[i];both=b['feasible'] and z['feasible'];is_front=i in front_indices
                if is_front and z['feasible']: checked_front.append(z['F'])
                row=dict(scenario=scenario,seed=seed,individual=i,is_30s_front=bool(is_front),feasible_30s=b['feasible'],feasible_15s=z['feasible'],classification_changed=b['feasible']!=z['feasible'],reason_15s=z['reason'],final_distance_15s=z['final_distance_m'])
                for j,name in enumerate(['fuel','time_s','exposure']):
                    row[name+'_30s']=b['F'][j];row[name+'_15s']=z['F'][j];row[name+'_change_pct']=100*(z['F'][j]/b['F'][j]-1) if both and b['F'][j] else None
                checks.append(row)
            pd.DataFrame(checks).to_csv(folder/'verification_15s.csv',index=False)
            pd.DataFrame(checked_front,columns=['fuel','time_s','exposure']).to_csv(folder/'front_15s_replayed.csv',index=False)
            hv15=float(m.HV(ref_point=np.ones(3)*1.1)(np.array(checked_front)/scale)) if checked_front else 0.
            pd.DataFrame(best['track']).to_csv(out/f'track_{scenario}_{seed}.csv',index=False)
            save_json(folder/'population.json',evaluated)
            record=dict(scenario=scenario,seed=seed,evaluations=evaluations,optimization_seconds=seconds,hv3d=hv,hv3d_15s_replayed_front=hv15,successful_run=bool(len(front)),front_size=len(front),best_index=best_index,verification_classification_changes=sum(r['classification_changed'] for r in checks),evaluation_reasons=reasons,**{k:v for k,v in best.items() if k!='track'})
            save_json(folder/'done.json',record);completed+=1;aggregate(out,config)
            log(f'KONIEC {scenario} seed={seed}, sukces={record["successful_run"]}, HV3D={hv:.6f}; {completed}/{config["planned_runs"]}')
    aggregate(out,config)
    from plot_results import plot
    plot(ROOT/'case.json',out)
    save_json(out/'COMPLETE.json',dict(completed_runs=completed,planned_runs=config['planned_runs'],smoke=args.smoke))
    log(f'GOTOWE: {out / "summary.csv"}')
    log(f'Kontrola 15 s: {out / "verification_15s.csv"}')

if __name__=='__main__': main()
