"""Case-level paired inference; 36 predeclared balanced comparisons."""
import itertools
import numpy as np
import pandas as pd
from common import rng,atomic
from optimize import METHODS,METRICS

def holm(p):
    p=np.asarray(p,float);order=np.argsort(p,kind='stable');out=np.empty(len(p));out[order]=np.minimum(1,np.maximum.accumulate((len(p)-np.arange(len(p)))*p[order]));return out

def paired_effect(values,dates,namespace,nboot=10000):
    v=np.asarray(values,float);dates=np.asarray(dates);n=len(v)
    if not n:return dict(n_cases=0,effect=None,ci95=None,p=1.,cluster_ci95=None,n_days=0,leave_one_day_out={})
    random=rng(namespace,'inference');means=random.choice(v,(nboot,n),replace=True).mean(axis=1)
    if n<=16:
        signs=np.array(list(itertools.product([-1,1],repeat=n)));p=float(np.mean(np.abs(signs@v/n)>=abs(v.mean())-1e-12))
    else:
        null=random.choice([-1,1],(nboot,n))@v/n;p=float((1+np.sum(np.abs(null)>=abs(v.mean())-1e-12))/(nboot+1))
    days=np.unique(dates);cluster=[]
    for _ in range(nboot):
        sampled=random.choice(days,len(days),replace=True);cluster.append(np.concatenate([v[dates==d] for d in sampled]).mean())
    loo={str(d):float(v[dates!=d].mean()) if np.any(dates!=d) else None for d in days}
    return dict(n_cases=n,effect=float(v.mean()),ci95=np.quantile(means,[.025,.975]).tolist(),p=p,cluster_ci95=np.quantile(cluster,[.025,.975]).tolist() if len(days)>1 else None,n_days=len(days),leave_one_day_out=loo)

def analyze(raw,out,config,nominal):
    out.mkdir(exist_ok=True);d=pd.DataFrame(raw)
    if d.empty:return
    for column in [*METRICS,'final_distance_m','min_distance_m']:d[column]=pd.to_numeric(d[column],errors='raise').astype(float)
    d.to_csv(out/'raw_trials.csv',index=False)
    summary=d.groupby(['case_id','method','preference','restart','level'],dropna=False).agg(n=('success','size'),success=('success','mean'),mean_final_distance_m=('final_distance_m','mean'),mean_min_distance_m=('min_distance_m','mean')).reset_index()
    summary.to_csv(out/'restart_summary.csv',index=False)
    d.groupby(['method','preference','level','reason'],dropna=False).size().rename('n').to_csv(out/'failure_reasons.csv')
    # Scenario tails are descriptive within restart, never independent inferential units.
    for metric in METRICS:
        tails=d[d.success].groupby(['case_id','method','preference','restart','level'])[metric].quantile([.05,.5,.95,.99]).unstack().reset_index()
        if tails.empty:tails=pd.DataFrame(columns=['case_id','method','preference','restart','level',.05,.5,.95,.99])
        tails.to_csv(out/('quantiles_'+metric+'.csv'),index=False)
        case_tails=tails.groupby(['case_id','method','preference','level'])[[.05,.5,.95,.99]].mean().reset_index()
        ci=[]
        for (method,pref,level),g in case_tails.groupby(['method','preference','level']):
            for q in [.05,.5,.95,.99]:
                v=g[q].dropna().to_numpy();r=rng('descriptive-tail-v2',metric,method,pref,level,q)
                boot=r.choice(v,(config['analysis']['bootstrap'],len(v)),replace=True).mean(axis=1)
                ci.append(dict(method=method,preference=pref,level=level,quantile=q,n_cases=len(v),mean_case_quantile=float(v.mean()),ci95_low=float(np.quantile(boot,.025)),ci95_high=float(np.quantile(boot,.975)),estimand='mean of case means of within-restart completed-voyage quantile; descriptive'))
        pd.DataFrame(ci,columns=['method','preference','level','quantile','n_cases','mean_case_quantile','ci95_low','ci95_high','estimand']).to_csv(out/('tail_uncertainty_'+metric+'.csv'),index=False)
    effects=[];case_rows=[];b=d[d.preference=='balanced']
    for a,z in itertools.combinations(METHODS,2):
        keys=['case_id','date','restart','level','scenario']
        pairs=b[b.method==a].merge(b[b.method==z],on=keys,suffixes=('_a','_b'),validate='one_to_one')
        for level in ['low','medium','high']:
            p=pairs[pairs.level==level].copy()
            for metric in ['success',*METRICS]:
                subset=p if metric=='success' else p[p.success_a&p.success_b]
                diff=subset[metric+'_a'].astype(float)-subset[metric+'_b'].astype(float)
                subset=subset.assign(difference=diff)
                restart=subset.groupby(['case_id','date','restart']).difference.agg(['mean','count']).reset_index()
                cases=restart.groupby(['case_id','date'])['mean'].mean().reset_index()
                res=paired_effect(cases['mean'],cases.date,config['analysis']['statistics_namespace']+a+z+level+metric,config['analysis']['bootstrap'])
                res.update(method_a=a,method_b=z,level=level,metric=metric,common_trials=len(subset),all_paired_trials=len(p),missing_trials=len(p)-len(subset),n_restarts=len(restart),estimator='equal scenario means within restart, equal available restart means within case, equal case means')
                effects.append(res)
                for row in cases.to_dict('records'):case_rows.append(dict(row,method_a=a,method_b=z,level=level,metric=metric))
    adjusted=holm([e['p'] for e in effects])
    for e,p in zip(effects,adjusted):e['p_holm_36']=p
    atomic(out/'statistics_balanced.json',effects);pd.DataFrame(case_rows).to_csv(out/'paired_case_effects.csv',index=False)
    # Separate nominal HV family: feasible alternatives only, no Monte Carlo points.
    nh=pd.DataFrame(nominal)
    if len(nh):
        pivot=nh[nh.method!='aco'].pivot(index=['case_id','date','restart'],columns='method',values='hv').dropna()
        if set(['random_nsga2','seeded_nsga2']).issubset(pivot.columns):
            diff=(pivot.seeded_nsga2-pivot.random_nsga2).groupby(['case_id','date']).mean().reset_index(name='difference')
            atomic(out/'statistics_nominal_hv.json',paired_effect(diff.difference,diff.date,'statistics-hv-v2',config['analysis']['bootstrap']))
