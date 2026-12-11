"""Windows CLI. Imports and worker startup are deliberately under the main guard."""
import os
for _key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS']: os.environ[_key]='1'
import argparse,json,time,gzip,traceback,sys,platform,importlib.metadata,copy
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from concurrent.futures import ProcessPoolExecutor,wait,FIRST_COMPLETED
from common import ROOT,config,atomic_json,digest

def read_result(path):
    from result_codec import decode
    with gzip.open(path,'rt',encoding='utf8') as f: return decode(json.load(f))
def write_result(path,result):
    path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix('.tmp')
    # Lossless JSON is unchanged after decoding; encode in one pass instead of
    # millions of small writes and use faster compression for large populations.
    from result_codec import encode
    payload=json.dumps(encode(result),allow_nan=False,separators=(',',':')).encode('utf8')
    with gzip.open(tmp,'wb',compresslevel=1) as f: f.write(payload)
    os.replace(tmp,path)
def source_hash():
    names=['common.py','environment.py','prepare_ais.py','simulator.py','graph_seed.py','algorithms.py','experiment.py','result_codec.py']
    return digest({name:(ROOT/name).read_text(encoding='utf8') for name in names})
def identity(c,manifest):
    versions={name:importlib.metadata.version(name) for name in ['numpy','scipy','pandas','pymoo','pyproj','netCDF4']}
    return digest({'config':c,'manifest':manifest['hash'],'code':source_hash(),'versions':versions,'python':sys.version})
def task_plan(c,manifest,mode,stage='all'):
    opt=c['optimization']; cases=manifest['cases']; tasks=[]
    def add(stage,cases,dims,methods,restarts,budget,pop,scenarios,extra=None):
        for case in cases:
            for scenario in scenarios:
                for D in dims:
                    for restart in range(restarts):
                        # Shared seed key for all algorithms and dimensions.
                        seed=int(digest([c['seed'],case['case_id'],scenario,restart])[:8],16)
                        for method in methods:
                            row={'stage':stage,'case':case,'scenario':scenario,'D':D,'restart':restart,'method':method,'seed':seed,'budget':budget,'population':pop,'extra':extra or {}}
                            row['task_id']=digest(row)[:20]; tasks.append(row)
    if mode=='smoke': add('smoke',cases[:1],[20],opt['methods']+['MOEDA_DIAG','MOEDA_NOELITE','MOEDA_NOARCHIVE'],1,80,40,['full'])
    elif mode=='pilot': add('pilot',cases[:c['pilot']['cases']],c['pilot']['dimensions'],opt['methods']+['MOEDA_DIAG'],c['pilot']['restarts'],c['pilot']['budget'],opt['population'],['full'])
    else:
        if stage in ['all','main']: add('main',cases,[80],opt['methods'],opt['restarts'],opt['budget'],opt['population'],opt['scenarios'])
        if stage in ['all','scaling']: add('scaling',cases,opt['dimensions'],opt['methods']+['MOEDA_DIAG'],opt['restarts'],opt['budget'],opt['population'],opt['scenarios'])
        if stage in ['all','ablation']: add('ablation',cases,[80],['MOEDA','MOEDA_DIAG','MOEDA_NOELITE','MOEDA_NOARCHIVE'],5,opt['budget'],opt['population'],['full'])
        if stage in ['all','sensitivity']:
            s=c['sensitivity']
            for pop in s['populations']: add('sensitivity_population',cases,[80],['MOEDA'],s['restarts'],opt['budget'],pop,['full'])
            for ratio in s['elite_ratios']: add('sensitivity_elites',cases,[80],['MOEDA'],s['restarts'],opt['budget'],opt['population'],['full'],{'elite_ratio':ratio})
            for budget in s['budgets']: add('sensitivity_budget',cases,[80],['MOEDA'],s['restarts'],budget,opt['population'],['full'])
            for key in ['nomoto_T_s','nomoto_K_per_s']:
                for value in s[key]: add('sensitivity_'+key,cases,[80],['MOEDA'],s['restarts'],opt['budget'],opt['population'],['full'],{key:value})
    return tasks

def worker(task,c,run_hash,out):
    try:
        from simulator import Simulator
        from algorithms import run
        local=copy.deepcopy(c)
        for k,v in task['extra'].items():
            if k in local['simulation']: local['simulation'][k]=v
        started=time.perf_counter(); sim=Simulator(local,task['case'],task['scenario'])
        result=run(sim,task['method'],task['D'],task['budget'],task['population'],task['seed'],local,task['extra'].get('elite_ratio'))
        result.update(task=task,run_hash=run_hash,complete=True,configuration=c,worker_total_seconds=time.perf_counter()-started)
        write_result(Path(out)/(task['task_id']+'.json.gz'),result)
        return {k:result[k] for k in ['worker_total_seconds','peak_process_ram_mb','evaluations']}
    except Exception:
        atomic_json(Path(out)/(task['task_id']+'.error.json'),{'task':task,'run_hash':run_hash,'traceback':traceback.format_exc()}); raise

def progress(done,total,start,timings,workers,label='',predicted_remaining=None):
    elapsed=time.perf_counter()-start
    remaining=predicted_remaining if predicted_remaining is not None else ((elapsed/done*(total-done)) if done else None)
    eta='unavailable' if remaining is None else str(datetime.now(ZoneInfo('Europe/Warsaw'))+timedelta(seconds=remaining))
    message=f'{label} completed={done}/{total} {100*done/max(total,1):.1f}% elapsed={elapsed:.1f}s remaining_s={remaining} finish_Warsaw={eta} ETA={"pilot-based provisional" if predicted_remaining is not None else "provisional"} workers={workers}'
    print(message,flush=True)
    with (ROOT/'audit/progress.log').open('a',encoding='utf8') as f: f.write(message+'\n')

def execute(c,manifest,mode,workers,stage='all',limit=None):
    if workers<1 or workers>6: raise ValueError('Supported worker count: 1..6 on this 32 GB machine')
    if c['simulation']['horizon_s']!=c['ais']['duration_s']: raise ValueError('Horizon differs from frozen AIS endpoint duration')
    run_hash=identity(c,manifest); out=ROOT/c['output_dir']/run_hash[:12]/f'{mode}_w{workers}'; out.mkdir(parents=True,exist_ok=True)
    tasks=task_plan(c,manifest,mode,stage); plan={'mode':mode,'workers':workers,'tasks':len(tasks),'evaluations':sum(t['budget'] for t in tasks),'run_hash':run_hash,'config':c,'manifest_hash':manifest['hash'],'environment_mapped_MB':sum(p.stat().st_size for p in (ROOT/'cache/environment').glob('*.npy'))/2**20,'memory_note':'read-only NPY mmap shared by OS; per-process peak RSS also includes mapped pages','stage_counts':{s:sum(t['stage']==s for t in tasks) for s in sorted(set(t['stage'] for t in tasks))}}
    rates={}
    for p in (out.parent/f'pilot_w{workers}').glob('*.json.gz'):
        r=read_result(p); key=(r['task']['method'],r['task']['D']); rates.setdefault(key,[]).append(r['worker_total_seconds']/r['evaluations'])
    forecasts={}
    for task in tasks:
        rate=rates.get((task['method'],task['D']))
        forecasts[task['task_id']]=sum(rate)/len(rate)*task['budget']/workers if rate else None
    plan['forecast_seconds_measured_groups_only']={s:sum(forecasts[t['task_id']] or 0 for t in tasks if t['stage']==s) for s in plan['stage_counts']}
    plan['tasks_without_pilot_rate']=sum(v is None for v in forecasts.values())
    atomic_json(out/'plan.json',plan); print(json.dumps({k:v for k,v in plan.items() if k!='config'},indent=2),flush=True)
    pending=[]; skipped=0
    for task in tasks:
        p=out/(task['task_id']+'.json.gz')
        try:
            r=read_result(p)
            valid=r.get('complete') is True and r.get('run_hash')==run_hash and r.get('evaluations')==task['budget'] and r.get('task')==task and len(r['F'])==task['budget'] and len(r['metrics'])==task['budget']
        except (OSError,ValueError,KeyError,EOFError): valid=False
        if valid: skipped+=1
        else: pending.append(task)
    if limit is not None: pending=pending[:limit]
    print(f'Valid completed={skipped}; scheduled now={len(pending)}',flush=True)
    started=time.perf_counter(); timings=[]; done=0
    if workers==1:
        for task in pending:
            timings.append(worker(task,c,run_hash,str(out))); done+=1
            remaining_tasks=pending[done:]; prediction=sum(forecasts[t['task_id']] for t in remaining_tasks) if remaining_tasks and all(forecasts[t['task_id']] is not None for t in remaining_tasks) else None
            progress(done,len(pending),started,timings,workers,f'{task["stage"]}/{task["method"]}/D{task["D"]}',prediction)
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures={pool.submit(worker,t,c,run_hash,str(out)):t for t in pending}
            while futures:
                finished,_=wait(futures,timeout=20,return_when=FIRST_COMPLETED)
                for f in finished:
                    timings.append(f.result()); del futures[f]; done+=1
                remaining_tasks=list(futures.values()); prediction=sum(forecasts[t['task_id']] for t in remaining_tasks) if remaining_tasks and all(forecasts[t['task_id']] is not None for t in remaining_tasks) else None
                progress(done,len(pending),started,timings,workers,'parallel '+','.join(sorted(set(t['stage'] for t in remaining_tasks))),prediction)
    timing={'mode':mode,'workers':workers,'wall_seconds':time.perf_counter()-started,'completed_this_invocation':done,'skipped':skipped,'measurements':timings,'run_hash':run_hash}
    atomic_json(out/f'invocation_{time.time_ns()}.json',timing)
    return out

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('mode',choices=['audit','prepare','smoke','pilot','full','resume','report','plan','verify'])
    parser.add_argument('--config'); parser.add_argument('--workers',type=int,default=1); parser.add_argument('--stage',default='all',choices=['all','main','scaling','ablation','sensitivity']); parser.add_argument('--resume-mode',default='full',choices=['smoke','pilot','full']); parser.add_argument('--limit',type=int); args=parser.parse_args(); c=config(args.config)
    if args.mode=='audit':
        from inspect_inputs import main as audit
        audit(); return
    if args.mode=='prepare':
        from environment import prepare
        from prepare_ais import prepare as ais
        prepare(c); ais(c); return
    versions={'python':sys.version,'executable':sys.executable,'platform':platform.platform()}
    for name in ['numpy','scipy','pandas','pymoo','pyproj','netCDF4','matplotlib','xarray']:
        try: versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError: versions[name]='missing'
    atomic_json(ROOT/'audit/runtime_versions.json',versions)
    manifest=json.loads((ROOT/'data/manifest.json').read_text())
    if not manifest['cases']: raise RuntimeError('No qualified AIS cases')
    if args.mode=='report':
        from reporting import report
        report(c,manifest); return
    if args.mode=='verify':
        from validation import verify
        verify(c,manifest); return
    if args.mode=='plan':
        tasks=task_plan(c,manifest,'full',args.stage); atomic_json(ROOT/'audit/full_plan.json',{'tasks':tasks,'evaluations':sum(t['budget'] for t in tasks),'run_hash':identity(c,manifest)}); print(f'{len(tasks)} tasks; {sum(t["budget"] for t in tasks):,} evaluations'); return
    mode=args.resume_mode if args.mode=='resume' else args.mode
    execute(c,manifest,mode,args.workers,args.stage,args.limit)
if __name__=='__main__': main()
