import json,time,itertools,html
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pymoo.indicators.hv import HV
from pymoo.indicators.igd_plus import IGDPlus
from common import ROOT,atomic_json,digest
from experiment import read_result,task_plan,identity
from algorithms import nondominated

def holm(values):
    values=np.asarray(values,float); out=np.full(len(values),np.nan); ix=np.flatnonzero(np.isfinite(values)); order=ix[np.argsort(values[ix])]; maximum=0
    for rank,i in enumerate(order): maximum=max(maximum,min(1,(len(order)-rank)*values[i])); out[i]=maximum
    return out
def paired_tests(df,metric,by='method'):
    # Mean restart -> mean case -> equal weight per ship; paired ships are inference units.
    group=['stage','scenario','D']; rows=[]
    for key,g in df.groupby(group):
        case=g.groupby(['case_id','mmsi',by])[metric].mean().reset_index()
        ship=case.groupby(['mmsi',by])[metric].mean().unstack(by)
        complete=ship.dropna()
        if len(ship.columns)>=3 and len(complete)>=3:
            res=stats.friedmanchisquare(*(complete[col].values for col in complete.columns))
            rows.append(dict(zip(group,key))|{'metric':metric,'test':'Friedman','comparison':'all','n_pairs':len(complete),'missing_pairs':len(ship)-len(complete),'ties':None,'p_value':float(res.pvalue),'rank_biserial':None})
        family=[]
        for a,b in itertools.combinations(ship.columns,2):
            pair=ship[[a,b]].dropna(); diff=(pair[a]-pair[b]).values; nonzero=diff[diff!=0]; ranks=stats.rankdata(abs(nonzero))
            effect=float(np.sum(ranks*np.sign(nonzero))/np.sum(ranks)) if len(nonzero) else 0.
            pv=float(stats.wilcoxon(diff).pvalue) if len(nonzero) else (1. if len(pair) else np.nan)
            cliffs=float(np.sign(pair[a].to_numpy()[:,None]-pair[b].to_numpy()[None,:]).mean()) if len(pair) else np.nan
            family.append(dict(zip(group,key))|{'metric':metric,'test':'Wilcoxon','comparison':f'{a} - {b}','n_pairs':len(pair),'missing_pairs':len(ship)-len(pair),'ties':int(np.sum(diff==0)),'p_value':pv,'rank_biserial':effect,'cliffs_delta_marginal_descriptive_only':cliffs,'mean_difference':float(np.mean(diff)) if len(diff) else np.nan})
        for row,adjusted in zip(family,holm([r['p_value'] for r in family])): row['p_holm']=adjusted; rows.append(row)
    return rows

def report(c,manifest):
    started=time.perf_counter(); base=ROOT/c['output_dir']/identity(c,manifest)[:12]; out=base/'report'; out.mkdir(parents=True,exist_ok=True)
    results=[]
    for p in base.glob('*_w*/*.json.gz'):
        r=read_result(p)
        if not r.get('complete') or r['run_hash']!=identity(c,manifest): continue
        r['workers']=int(p.parent.name.rsplit('_w',1)[1]); r['source_file']=str(p)
        r['front_metrics']=[r['metrics'][i] for i in r['front_indices']]
        best_infeasible=int(np.argmin(np.array(r['G']).ravel())); r['best_infeasible']=r['metrics'][best_infeasible]; r['best_infeasible_index']=best_infeasible
        # Drop large evaluated populations immediately: report never retains all X/F/G in RAM.
        for key in ['X','F','G','metrics']: del r[key]
        results.append(r)
    if not results: raise RuntimeError('No completed results for current code/config/manifest hash')
    # Exclude repeated worker configurations from reference construction and scientific replication.
    unique={}
    for r in sorted(results,key=lambda r:r['workers']): unique.setdefault(r['task']['task_id'],r)
    references={}; groups={}
    for r in unique.values():
        t=r['task']; group=(t['stage'],t['case']['case_id'],t['scenario'],json.dumps({k:v for k,v in t['extra'].items() if k.startswith('nomoto')},sort_keys=True)); r['group']=group; groups.setdefault(group,[]).append(r)
    for group,rs in groups.items():
        fronts=[np.asarray(h['front']) for r in rs for h in r['history'] if h['front']]
        if fronts:
            all_f=np.unique(np.vstack(fronts),axis=0); lo=all_f.min(axis=0); span=np.maximum(all_f.max(axis=0)-lo,1e-9); ref=all_f[nondominated(all_f,np.zeros((len(all_f),1)))]
            references[group]={'lower':lo.tolist(),'span':span.tolist(),'reference_front':ref.tolist(),'hv_reference':c['statistics']['hv_reference'],'result_task_ids':sorted(r['task']['task_id'] for r in rs)}
        else: references[group]={'status':'no_feasible_reference','result_task_ids':sorted(r['task']['task_id'] for r in rs)}
    atomic_json(out/'references.json',{json.dumps(k):v for k,v in references.items()})
    def indicators(front,ref):
        if not front: return 0.,np.nan
        if 'lower' not in ref: return np.nan,np.nan
        normalized=(np.array(front)-ref['lower'])/ref['span']; reference=(np.array(ref['reference_front'])-ref['lower'])/ref['span']
        return float(HV(ref_point=np.array(ref['hv_reference']))(normalized)),float(IGDPlus(reference)(normalized))
    summaries=[]; histories=[]; fronts=[]; allmetrics=[]; telemetry=[]
    for r in unique.values():
        t=r['task']; ref=references[r['group']]; indicator_start=time.perf_counter(); hv,igd=indicators(r['front'],ref)
        common={'task_id':t['task_id'],'stage':t['stage'],'case_id':t['case']['case_id'],'mmsi':t['case']['mmsi'],'scenario':t['scenario'],'D':t['D'],'restart':t['restart'],'method':t['method'],'seed':t['seed'],'budget':t['budget'],'population':t['population'],'extra':json.dumps(t['extra'],sort_keys=True)}
        feasible=r['front_indices']; F=np.array(r['front'])
        if feasible:
            normalized=(F-ref['lower'])/ref['span']; scores=normalized@np.array(c['statistics']['weights']); best_local=int(np.argmin(scores)); best=feasible[best_local]; best_metrics=r['front_metrics'][best_local]; score=float(np.min(scores))
        else: best=r['best_infeasible_index']; best_metrics=r['best_infeasible']; score=np.nan
        row=common|{k:r[k] for k in ['evaluations','total_seconds','simulator_seconds','model_seconds','callback_seconds','peak_process_ram_mb','candidate_feasibility','worker_total_seconds']}|{'hypervolume':hv,'igd_plus':igd,'feasible_front':bool(feasible),'pareto_size':len(feasible),'weighted_score':score,'best_index':best,'graph_seconds':r['graph']['seconds']}|best_metrics
        summaries.append(row)
        for h in r['history']:
            hvh,igdh=indicators(h['front'],ref); histories.append(common|{k:v for k,v in h.items() if k!='front'}|{'hypervolume':hvh,'igd_plus':igdh})
        row['indicator_seconds']=time.perf_counter()-indicator_start
        fronts.extend(common|{'fuel_proxy_s':f[0],'exposure_s':f[1]} for f in r['front'])
        # Bounded diagnostic sample: all feasible frontier metrics and one best infeasible.
        allmetrics.extend(common|{'candidate':j}|m for j,m in zip(r['front_indices'],r['front_metrics']))
        if not r['front_indices']: allmetrics.append(common|{'candidate':best}|best_metrics)
        telemetry.extend(common|m for m in r['telemetry'])
    df=pd.DataFrame(summaries); hist=pd.DataFrame(histories); candidates=pd.DataFrame(allmetrics)
    aligned=[]
    for key,group in hist.groupby(['stage','case_id','scenario','D']):
        runs=[g.sort_values('evaluations') for _,g in group.groupby('task_id')]
        for axis in ['evaluations','seconds']:
            lower=max(g[axis].min() for g in runs); upper=min(g[axis].max() for g in runs)
            if lower>upper: continue
            grid=np.linspace(lower,upper,30) if axis=='seconds' else np.arange(np.ceil(lower/80)*80,upper+1,80)
            for run in runs:
                positions=np.searchsorted(run[axis].values,grid,side='right')-1
                for value,pos in zip(grid,positions):
                    if pos>=0:
                        row=run.iloc[pos]; aligned.append({k:row[k] for k in ['stage','case_id','mmsi','scenario','D','method','restart','task_id','hypervolume','igd_plus']}|{'axis':axis,'checkpoint':value})
    pd.DataFrame(aligned).to_csv(out/'convergence_common_grid.csv',index=False)
    df.to_csv(out/'runs.csv',index=False); hist.to_csv(out/'convergence_raw.csv',index=False); pd.DataFrame(fronts).to_csv(out/'pareto_fronts.csv',index=False); candidates.to_csv(out/'front_and_best_metrics.csv.gz',index=False,compression='gzip'); pd.DataFrame(telemetry).to_csv(out/'moeda_covariance_diagnostics.csv',index=False)
    metrics=['hypervolume','igd_plus','fuel_proxy_s','energy_proxy_s','co2_proxy','exposure_s','distance_m','candidate_feasibility','total_seconds','model_seconds','weighted_score']
    df.groupby(['stage','scenario','D','method','population','budget','extra'])[metrics].describe().to_csv(out/'descriptive_statistics.csv')
    # Cluster bootstrap on ships after equal-weight case aggregation.
    rng=np.random.default_rng(c['seed']); ci=[]
    for key,g in df.groupby(['stage','scenario','D','method']):
        for metric in metrics:
            v=g.groupby(['mmsi','case_id'])[metric].mean().groupby('mmsi').mean().dropna().to_numpy(); n=len(v)
            bounds=np.quantile(rng.choice(v,(c['statistics']['bootstrap_repetitions'],n)).mean(axis=1),[.025,.975]) if n>=2 else [np.nan,np.nan]
            sem=stats.sem(v) if n>1 else np.nan
            tci=stats.t.interval(.95,n-1,loc=v.mean(),scale=sem) if n>1 and sem>0 else ([v.mean(),v.mean()] if n>1 else [np.nan,np.nan])
            ci.append(dict(zip(['stage','scenario','D','method'],key))|{'metric':metric,'n_ships':n,'n_cases':g.case_id.nunique(),'mean':float(v.mean()) if n else np.nan,'sem':sem,'median':float(np.median(v)) if n else np.nan,'cv':float(np.std(v,ddof=1)/np.mean(v)) if n>1 and np.mean(v)!=0 else np.nan,'skewness':float(stats.skew(v)) if n>2 and np.ptp(v)>0 else np.nan,'kurtosis':float(stats.kurtosis(v)) if n>3 and np.ptp(v)>0 else np.nan,'ci95_low':bounds[0],'ci95_high':bounds[1],'ci95_t_low':tci[0],'ci95_t_high':tci[1],'status':'descriptive_only_small_n' if n<5 else 'ok'})
    pd.DataFrame(ci).to_csv(out/'ship_bootstrap_ci.csv',index=False)
    tests=[]
    infer_df=df[~df.stage.str.contains('sensitivity|calibration')]
    for metric in metrics: tests.extend(paired_tests(infer_df,metric))
    pd.DataFrame(tests).to_csv(out/'paired_tests_holm.csv',index=False)
    if telemetry:
        diag=pd.DataFrame(telemetry); diag['cluster_count']=diag.cluster_sizes.map(len); diag['fallback_fraction']=diag.fallbacks/diag.cluster_count
        diag.groupby(['stage','D','method'])[['seconds','elite_ratio_to_D','underdetermined_clusters','fallbacks','fallback_fraction']].agg(['mean','max','sum']).to_csv(out/'covariance_summary.csv')
    worker_series=[]
    for path in base.glob('pilot_w*/invocation_*.json'):
        row=json.loads(path.read_text())
        if row['completed_this_invocation']:
            worker_series.append({'workers':row['workers'],'tasks':row['completed_this_invocation'],'wall_seconds':row['wall_seconds'],'tasks_per_second':row['completed_this_invocation']/row['wall_seconds'],'peak_process_ram_mb':max(x['peak_process_ram_mb'] for x in row['measurements']),'conservative_sum_peak_mb':row['workers']*max(x['peak_process_ram_mb'] for x in row['measurements'])})
    pd.DataFrame(worker_series).to_csv(out/'worker_throughput.csv',index=False)
    # Scenario pairing uses identical aggregation and a separately declared family.
    scenario_tests=[]
    for method,g in infer_df.groupby('method'):
        swapped=g.copy(); swapped['method']=g['scenario']; swapped['scenario']=method
        for metric in metrics: scenario_tests.extend(paired_tests(swapped,metric))
    pd.DataFrame(scenario_tests).to_csv(out/'scenario_tests_holm.csv',index=False)
    candidates[['fuel_proxy_s','energy_proxy_s','co2_proxy','wave_exposure_s','current_exposure_s','exposure_s','distance_m']].corr(method='spearman').to_csv(out/'spearman_front_and_best_descriptive.csv')
    df.groupby(['case_id','method'])[metrics].mean().corr(method='spearman').to_csv(out/'spearman_case_means.csv')
    reason_rows=[]
    for r in unique.values():
        t=r['task']
        for reason,n in r['reasons'].items(): reason_rows.append({'stage':t['stage'],'scenario':t['scenario'],'D':t['D'],'method':t['method'],'reason':reason,'n':n})
    pd.DataFrame(reason_rows).groupby(['stage','scenario','D','method','reason'])['n'].sum().to_csv(out/'feasibility_reasons.csv')
    pd.DataFrame(manifest['cases']).to_csv(out/'weather_conditions.csv',index=False)
    # Technical worker comparisons are kept separate from algorithm restarts.
    timing=[]
    for r in results: timing.append({'workers':r['workers'],'method':r['task']['method'],'D':r['task']['D'],'task_id':r['task']['task_id'],'seconds':r['worker_total_seconds'],'peak_process_ram_mb':r['peak_process_ram_mb']})
    td=pd.DataFrame(timing); td.to_csv(out/'worker_timings.csv',index=False)
    full=task_plan(c,manifest,'full'); eta=[]
    pilot=df[df.stage.eq('pilot')|df.stage.str.startswith('calibration_')]
    rate_cache={}
    for stage,ts in itertools.groupby(sorted(full,key=lambda t:t['stage']),key=lambda t:t['stage']):
        ts=list(ts); estimates=[]; unavailable=0
        for t in ts:
            cache_key=(t['stage'],t['method'],t['D'],t['population'],json.dumps(t['extra'],sort_keys=True))
            if cache_key not in rate_cache:
                specific=pilot[(pilot.stage=='calibration_'+t['stage'])&(pilot.method==t['method'])&(pilot.D==t['D'])&(pilot.population==t['population'])&(pilot.extra==cache_key[-1])]
                matched=specific if len(specific) else pilot[(pilot.method==t['method'])&(pilot.D==t['D'])&(pilot.population==t['population'])&pilot.extra.eq('{}')]
                rate_cache[cache_key]=None if matched.empty else float((matched.worker_total_seconds/matched.evaluations).median())
            rate=rate_cache[cache_key]
            if rate is None: unavailable+=1; continue
            estimates.append(rate*t['budget'])
        eta.append({'stage':stage,'tasks':len(ts),'evals':sum(t['budget'] for t in ts),'covered_tasks':len(estimates),'unmeasured_tasks':unavailable,'sequential_hours_estimate':sum(estimates)/3600 if estimates else np.nan,'low_hours_factor_0_5':sum(estimates)/7200 if estimates else np.nan,'high_hours_factor_3':sum(estimates)/1200 if estimates else np.nan,'warning':'linear extrapolation from short pilot; larger archive and convergence costs may be nonlinear; missing dimensions/methods NOT extrapolated'})
    pd.DataFrame(eta).to_csv(out/'forecast.csv',index=False)
    if worker_series:
        throughput=pd.DataFrame(worker_series); serial=throughput[throughput.workers.eq(1)].tasks_per_second.median(); parallel=[]
        for _,worker_row in throughput.iterrows():
            speedup=worker_row.tasks_per_second/serial
            for row in eta: parallel.append(row|{'workers':int(worker_row.workers),'measured_pilot_speedup':float(speedup),'hours_point_estimate':row['sequential_hours_estimate']/speedup,'hours_low':row['low_hours_factor_0_5']/speedup,'hours_high':row['high_hours_factor_3']/speedup})
        pd.DataFrame(parallel).to_csv(out/'forecast_by_workers.csv',index=False)
    for stage,g in df.groupby('stage'):
        if stage.startswith('calibration_'): continue
        for metric,label in [('total_seconds','Total time [s]'),('hypervolume','HV (group-normalized)'),('candidate_feasibility','Candidate feasibility')]:
            fig,ax=plt.subplots(figsize=(7,4))
            for method,m in g.groupby('method'):
                line=m.groupby('D')[metric].mean(); ax.plot(line.index,line.values,'o-',label=method)
            ax.set(xlabel='Control dimension D',ylabel=label,title=stage); ax.legend(fontsize=7); fig.tight_layout(); fig.savefig(out/f'{stage}_dimension_{metric}.png',dpi=170); plt.close(fig)
        fig,ax=plt.subplots(figsize=(7,4))
        for method,m in g.groupby('method'): ax.scatter(m.total_seconds,m.hypervolume,label=method,alpha=.7)
        ax.set(xlabel='Optimization incl. graph and callbacks [s]',ylabel='HV',title=stage); ax.legend(fontsize=7); fig.tight_layout(); fig.savefig(out/f'{stage}_quality_time.png',dpi=170); plt.close(fig)
    for metric in ['hypervolume','igd_plus']:
        for axis in ['evaluations','seconds']:
            fig,ax=plt.subplots(figsize=(8,4))
            # Individual histories avoid averaging misaligned times. CSV allows common-grid reaggregation.
            plot_history=hist[hist.stage.eq('pilot')] if hist.stage.eq('pilot').any() else hist
            for method,g in plot_history.groupby('method'):
                first=True
                for _,run in g.groupby('task_id'):
                    ax.step(run[axis],run[metric],where='post',alpha=.35,label=method if first else None); first=False
            ax.set(xlabel=axis,ylabel=metric,title='Pilot histories; common-grid values in CSV'); ax.legend(fontsize=7); fig.tight_layout(); fig.savefig(out/f'convergence_{metric}_{axis}.png',dpi=170); plt.close(fig)
    for metric in ['hypervolume','igd_plus','fuel_proxy_s','energy_proxy_s','distance_m']:
        plot_df=df[df.stage.eq('pilot')] if df.stage.eq('pilot').any() else df
        fig,ax=plt.subplots(figsize=(8,4)); groups=[(m,g[metric].dropna()) for m,g in plot_df.groupby('method')]; groups=[(m,v) for m,v in groups if len(v)]
        if groups: ax.boxplot([v for _,v in groups],tick_labels=[m for m,_ in groups]); ax.tick_params(axis='x',labelrotation=25)
        ax.set(ylabel=metric,title='Descriptive pilot/smoke distribution; no independent-restart inference'); fig.tight_layout(); fig.savefig(out/f'boxplot_{metric}.png',dpi=170); plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4)); ax.scatter(candidates.energy_proxy_s,candidates.fuel_proxy_s,s=3,alpha=.2); ax.set(xlabel='Energy proxy [s]',ylabel='Fuel proxy [s]'); fig.tight_layout(); fig.savefig(out/'fuel_energy.png',dpi=170); plt.close(fig)
    cases=pd.DataFrame(manifest['cases']); fig,axs=plt.subplots(1,3,figsize=(11,3))
    for ax,col in zip(axs,['mean_wave_m','mean_current_ms','mean_wind_ms']): ax.bar(np.arange(len(cases)),cases[col]); ax.set(title=col,xlabel='Frozen case index')
    fig.tight_layout(); fig.savefig(out/'weather_conditions.png',dpi=170); plt.close(fig)
    # Route re-evaluation is explicitly outside the optimization budget and recorded.
    from simulator import Simulator
    from environment import Environment
    env=Environment(); tracks=json.loads((ROOT/'data/tracks.json').read_text()); route_cost=[]
    for case in manifest['cases'][:2]:
        selected=df[(df.case_id==case['case_id'])&df.stage.eq('pilot')&df.D.eq(80)&df.restart.eq(0)]
        if selected.empty: continue
        fig,ax=plt.subplots(figsize=(9,5)); track=tracks[case['case_id']]; x=np.array(track['lon']); y=np.array(track['lat']); margin=.12
        xx,yy=np.meshgrid(np.linspace(x.min()-margin,x.max()+margin,90),np.linspace(y.min()-margin,y.max()+margin,70)); v=env.sample(case['start_utc_s'],xx,yy)
        field=ax.pcolormesh(xx,yy,np.ma.masked_invalid(v['VHM0']),shading='auto',cmap='Blues'); fig.colorbar(field,ax=ax,label='Hm0 [m]')
        ax.quiver(xx[::8,::8],yy[::8,::8],v['uo'][::8,::8],v['vo'][::8,::8],scale=5)
        ax.plot(track['raw_lon'],track['raw_lat'],'k--',label='Observed AIS')
        for _,row in selected.iterrows():
            r=read_result(unique[row.task_id]['source_file']); sim=Simulator(c,case,row.scenario,env); t=time.perf_counter(); _,_,m=sim.evaluate([r['X'][int(row.best_index)]],trace=True); pts=np.array(m[0]['trajectory']); ax.plot(pts[:,0],pts[:,1],label=row.method+(' (infeasible)' if not m[0]['feasible'] else ''))
            route_cost.append({'task_id':row.task_id,'evaluations':1,'seconds':time.perf_counter()-t,'phase':'report_route_export'})
        ax.set(xlabel='Longitude [deg E]',ylabel='Latitude [deg N]',title=f'{case["case_id"]} | '+pd.Timestamp(case['start_utc_s'],unit='s',tz='UTC').isoformat()); ax.legend(fontsize=7); fig.tight_layout(); fig.savefig(out/f'route_{case["case_id"]}.png',dpi=170); plt.close(fig)
    pd.DataFrame(route_cost).to_csv(out/'report_extra_evaluations.csv',index=False)
    atomic_json(out/'report_cost.json',{'seconds':time.perf_counter()-started,'simulator_evaluations':len(route_cost),'source_tasks':len(unique),'status':'pilot_only_no_full_benchmark_conclusions'})
    images=''.join(f'<figure><img src="{p.name}" style="max-width:100%"><figcaption>{html.escape(p.stem)}</figcaption></figure>' for p in sorted(out.glob('*.png')))
    page='<meta charset="utf-8"><title>Exp4 AIS — raport</title><style>body{font:16px system-ui;max-width:1100px;margin:40px auto}table{border-collapse:collapse}td,th{padding:6px;border:1px solid #ccc}</style><h1>Exp4 AIS — wyniki techniczne</h1><p>Pilot nie jest pełnym benchmarkiem. Mały budżet i mała liczba statków nie uzasadniają wniosków o przewadze algorytmu. Paliwo, energia i CO₂ są proxy; maska braków nie zastępuje mapy nawigacyjnej.</p>'+df[['stage','method','D','hypervolume','igd_plus','candidate_feasibility','distance_m','total_seconds']].to_html(index=False)+pd.DataFrame(eta).to_html(index=False)+images
    (out/'report.html').write_text(page,encoding='utf8'); print(f'Report: {out}',flush=True)
