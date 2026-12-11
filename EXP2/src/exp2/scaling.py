"""Controlled one-factor-at-a-time measurements, separate from method-comparison outcomes."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .common import read_json,write_json,fingerprint
from .environment import Environment
from .optimize import run
from .checkpoints import Jobs

def benchmark(config,manifest,env,out,jobs):
    settings=config['scaling'];cases=[]
    for group in ['low','middle','high']:
        pool=[c for c in manifest['cases'] if c['variability_group']==group]
        if pool:cases.append(pool[len(pool)//2])
    cases=cases[:settings['case_count']];rows=[];calls=0
    conditions=[('population_fixed_budget',int(p),int(settings['fixed_budget'])) for p in settings['population_sizes']]
    conditions += [('budget_fixed_population',int(settings['fixed_population']),int(b)) for b in settings['budget_levels']]
    for case in cases:
        for experiment,pop,budget in conditions:
            if budget%pop:raise ValueError('Scaling budget must be divisible by population')
            for rep in range(settings['repeats']):
                name=f"scaling/{case['case_id']}_{experiment}_{pop}_{budget}_{rep}.json"
                print(' SCALING',name,flush=True)
                result=jobs.do(name,lambda:run(case,env,config,settings['seed_base']+rep,None,False,pop,budget,progress=jobs.heartbeat))
                res=result['resources'];calls+=result['actual_simulator_calls']
                rows.append(dict(case_id=case['case_id'],variability_group=case['variability_group'],experiment=experiment,population=pop,budget=budget,repeat=rep,actual_calls=result['actual_simulator_calls'],optimizer_s=result['optimizer_s'],cpu_s=res['cpu_s'],rss_peak_mib=res['rss_peak_sampled_bytes']/2**20,rss_increment_mib=res['rss_peak_increment_bytes']/2**20,hv=result['hv'],success=result['successful_run']))
                pd.DataFrame(rows).to_csv(Path(out)/'scaling_measurements.csv',index=False)
    df=pd.DataFrame(rows);group=['case_id','variability_group','experiment','population','budget']
    df.groupby(group)[['optimizer_s','cpu_s','rss_peak_mib','rss_increment_mib']].agg(['mean','std','median','min','max']).to_csv(Path(out)/'scaling_descriptive.csv')
    write_json(Path(out)/'scaling_summary.json',dict(complete=True,jobs=len(rows),actual_simulator_calls=calls,case_ids=[c['case_id'] for c in cases],design=settings,independent_from_main_comparison=True,note='Repeated unseeded optimization of identical cases; fixed budget when changing population, fixed population when changing budget. Process RSS includes environment and allocator retention. Graph scaling is the main 2x2 grid experiment; do not infer asymptotic exponents from three levels.'))
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout='constrained')
    for ax,experiment,xcol in zip(axes,['population_fixed_budget','budget_fixed_population'],['population','budget']):
        for case_id,part in df[df.experiment==experiment].groupby('case_id'):
            a=part.groupby(xcol).optimizer_s.agg(['mean','std']);ax.errorbar(a.index,a['mean'],yerr=a['std'].fillna(0),marker='o',capsize=3,label=case_id)
        ax.set(xlabel=xcol,ylabel='Optimizer wall time [s]',title=experiment.replace('_',' '));ax.legend(fontsize=6)
    fig.savefig(Path(out)/'scaling_time.png',dpi=170);plt.close(fig)
    return dict(jobs=len(rows),actual_simulator_calls=calls)

def standalone(config,prepared,out):
    from .runner import signature
    manifest=read_json(prepared/'manifest.json');identity=fingerprint(signature(config,prepared));out.mkdir(parents=True,exist_ok=True)
    meta=out/'scaling_identity.json'
    if meta.exists() and read_json(meta)['identity']!=identity:raise ValueError('Scaling checkpoint identity mismatch')
    write_json(meta,dict(identity=identity));benchmark(config,manifest,Environment(config),out,Jobs(out,identity))
