"""Full descriptive summaries, paired secondary endpoints, convergence and resource analyses."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .common import read_json,write_json

def describe(values):
    a=np.asarray(values,float);a=a[np.isfinite(a)]
    if not len(a):return dict(n=0,mean=None,sd=None,median=None,q25=None,q75=None,minimum=None,maximum=None)
    return dict(n=len(a),mean=float(a.mean()),sd=float(a.std(ddof=1)) if len(a)>1 else None,median=float(np.median(a)),q25=float(np.quantile(a,.25)),q75=float(np.quantile(a,.75)),minimum=float(a.min()),maximum=float(a.max()))

def day_cluster_ci(frame,column,repetitions,seed):
    d=frame.dropna(subset=[column]);days=list(d.departure_date_utc.unique())
    if len(days)<3:return dict(n_days=len(days),ci95=None,note='Fewer than three date clusters')
    groups=[d.loc[d.departure_date_utc==day,column].to_numpy() for day in days];rng=np.random.default_rng(seed)
    estimates=[]
    for _ in range(repetitions):estimates.append(np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]).mean())
    return dict(n_days=len(days),mean_difference=float(d[column].mean()),ci95=np.quantile(estimates,[.025,.975]).tolist(),note='Departure-date cluster sensitivity, not proof of environmental independence; nearby days can also be correlated')

def extended_report(out,config,summary,case_summaries):
    from .report import paired_inference,holm
    out=Path(out);rows=[];hist=[];resources=[];failures=[];graph_conditions=[]
    for cs in case_summaries:
        c=cs['case'];cid=c['case_id'];folder=out/cid;seeds=len(set(r['seed'] for r in cs['runs']))
        for desc in cs['runs']:
            r=read_json(folder/desc['file']);b=r['best'];res=r.get('resources',{});method='seeded' if r['seeded'] else 'random';seed_cost=cs['seed_pipeline_s'] if r['seeded'] else 0.
            rows.append(dict(case_id=cid,mmsi=c['mmsi'],departure_date_utc=c['start_utc'][:10],variability_group=c['variability_group'],variability_rms=c['variability_rms'],method=method,seed=r['seed'],seed_available=cs['seed_available'],success=int(r['successful_run']),feasible=b['feasible'],fuel_kg=b['F'][0],time_s=b['F'][1],exposure_s=b['F'][2],co2_kg=b['co2_model_kg'],energy_mj=b['fuel_energy_mj'],final_error_m=b['final_error_m'],hv=r['hv'],weighted_score=float(np.dot(config['analysis']['weights'],np.array(b['F'])/r['normalization'])),optimizer_s=r['optimizer_s'],procedure_s=r['procedure_s'],amortized_procedure_s=r['optimizer_s']+seed_cost/seeds,rss_peak_mib=res.get('rss_peak_sampled_bytes',np.nan)/2**20,rss_increment_mib=res.get('rss_peak_increment_bytes',np.nan)/2**20,cpu_s=res.get('cpu_s'),reason=b['reason'],calls=r['actual_simulator_calls']))
            for point in r.get('convergence',[]):hist.append(dict(case_id=cid,variability_group=c['variability_group'],method=method,seed=r['seed'],**point))
            resources.append(dict(case_id=cid,stage='optimizer',method=method,seed=r['seed'],**res))
            failures.extend(dict(case_id=cid,method=method,seed=r['seed'],reason=k,evaluations=v) for k,v in r['failure_counts'].items())
        for g in read_json(folder/'graphs.json'):
            resources.append(dict(case_id=cid,stage='graph',method='dynamic' if g['dynamic'] else 'static',spacing_m=g['spacing_requested_m'],time_bin_s=g['time_bin_s'],expanded=g['expanded'],grid_nodes=g.get('grid_nodes'),labels_stored=g.get('labels_stored'),edge_attempts=g.get('edge_attempts'),heap_peak_entries=g.get('heap_peak_entries'),**g.get('resources',{})))
            if 'simulation' in g:
                b=g['simulation'];graph_conditions.append(dict(case_id=cid,variability_group=c['variability_group'],dynamic=g['dynamic'],spacing_m=g['spacing_requested_m'],time_bin_s=g['time_bin_s'],feasible=b['feasible'],fuel_kg=b['F'][0],time_s=b['F'][1],exposure_s=b['F'][2],search_s=g['search_s'],expanded=g['expanded']))
    df=pd.DataFrame(rows);df.to_csv(out/'runs_extended.csv',index=False);pd.DataFrame(resources).to_csv(out/'resources.csv',index=False);pd.DataFrame(failures).to_csv(out/'evaluation_failure_counts.csv',index=False)
    desc=[];physical=set(['fuel_kg','time_s','exposure_s','co2_kg','energy_mj','weighted_score'])
    metrics=config['analysis']['descriptive_metrics']+['weighted_score','amortized_procedure_s','success']
    for (cid,method),part in df.groupby(['case_id','method']):
        for metric in metrics:
            a=part.loc[part.feasible,metric] if metric in physical else part[metric]
            desc.append(dict(level='within_case_restarts',case_id=cid,method=method,metric=metric,population='feasible representatives' if metric in physical else 'all runs',**describe(a)))
    case_means=[]
    for (cid,method),part in df.groupby(['case_id','method']):
        row=dict(case_id=cid,method=method,variability_group=part.variability_group.iloc[0])
        for metric in metrics:row[metric]=(part.loc[part.feasible,metric] if metric in physical else part[metric]).mean()
        case_means.append(row)
    cm=pd.DataFrame(case_means);cm.to_csv(out/'method_case_means.csv',index=False)
    for method,part in cm.groupby('method'):
        for metric in metrics:desc.append(dict(level='between_case_means',case_id='ALL',method=method,metric=metric,population='equal-weight vessel means',**describe(part[metric])))
    pd.DataFrame(desc).to_csv(out/'descriptive_all_metrics.csv',index=False)
    pairs=[]
    for (cid,seed),part in df.groupby(['case_id','seed']):
        a=part[part.method=='random'].iloc[0];b=part[part.method=='seeded'].iloc[0];both=bool(a.feasible and b.feasible)
        row=dict(case_id=cid,seed=seed,departure_date_utc=a.departure_date_utc,variability_group=a.variability_group,seed_available=bool(a.seed_available),both_feasible=both)
        for metric in metrics:row[metric]=float(b[metric]-a[metric]) if metric not in physical or both else np.nan
        pairs.append(row)
    pair=pd.DataFrame(pairs);pair.to_csv(out/'paired_all_metrics.csv',index=False)
    effects=pair.groupby(['case_id','departure_date_utc','variability_group'],as_index=False)[metrics].mean();effects.to_csv(out/'case_effects_all_metrics.csv',index=False)
    settings=config['analysis'];secondary={metric:paired_inference(effects[metric],settings['bootstrap_replicates'],settings['bootstrap_seed'],effects.variability_group) for metric in settings['secondary_endpoints']}
    write_json(out/'secondary_statistics.json',dict(family='secondary (separate Holm family from the three primary endpoints)',results=holm(secondary)))
    write_json(out/'departure_day_cluster_sensitivity.json',{metric:day_cluster_ci(effects,metric,settings['bootstrap_replicates'],settings['bootstrap_seed']) for metric in ['success','hv','fuel_kg','time_s','exposure_s']})
    by_variability=[]
    for group,part in effects.groupby('variability_group'):
        for metric in ['success','hv','fuel_kg','time_s','exposure_s']:by_variability.append(dict(variability_group=group,metric=metric,**describe(part[metric])))
    pd.DataFrame(by_variability).to_csv(out/'effects_by_variability.csv',index=False)
    graph_df=pd.DataFrame(graph_conditions);sensitivity=[]
    if len(graph_df):
        for (cid,dynamic),part in graph_df.groupby(['case_id','dynamic']):
            for varying,fixed in [('spacing_m','time_bin_s'),('time_bin_s','spacing_m')]:
                for constant,g in part.groupby(fixed):
                    g=g.sort_values(varying)
                    if len(g)!=2:continue
                    a,b=g.iloc[0],g.iloc[1]
                    row=dict(case_id=cid,dynamic=dynamic,varying=varying,fixed=fixed,fixed_value=constant,from_value=a[varying],to_value=b[varying],both_feasible=bool(a.feasible and b.feasible))
                    for metric in ['fuel_kg','time_s','exposure_s','search_s','expanded']:row[metric+'_delta']=float(b[metric]-a[metric])
                    sensitivity.append(row)
    pd.DataFrame(sensitivity).to_csv(out/'graph_resolution_sensitivity.csv',index=False)
    if hist:
        history=pd.DataFrame(hist);history.to_csv(out/'convergence_all_runs.csv',index=False)
        # Aggregate restarts within vessel first; then compare equal-weight cases.
        h=history.groupby(['case_id','method','evaluations'],as_index=False)[['hv','feasible_count','best_weighted_feasible']].mean();h.to_csv(out/'convergence_case_means.csv',index=False)
        fig,axes=plt.subplots(1,2,figsize=(11,4),layout='constrained')
        for method,part in h.groupby('method'):
            a=part.groupby('evaluations').hv.agg(['mean','median',lambda x:x.quantile(.25),lambda x:x.quantile(.75)])
            axes[0].plot(a.index,a['mean'],label=method);axes[0].fill_between(a.index,a.iloc[:,2],a.iloc[:,3],alpha=.2)
            b=part.groupby('evaluations').best_weighted_feasible.mean();axes[1].plot(b.index,b,label=method)
        axes[0].set(xlabel='Actual simulator calls',ylabel='Feasible HV',title='Mean and interquartile range across vessel means');axes[1].set(xlabel='Actual simulator calls',ylabel='Best feasible weighted score',title='Equal-weight case mean where feasible')
        for ax in axes:ax.legend()
        fig.savefig(out/'convergence.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(12,4),layout='constrained')
    for ax,metric,label in zip(axes,['hv','fuel_kg','procedure_s'],['HV difference','Model fuel difference [kg]','Cold-start time difference [s]']):
        values=effects[metric].to_numpy();ax.axhline(0,color='.5',lw=1);ax.scatter(np.arange(len(values)),values,s=20);ax.set(xlabel='Case index',ylabel=label)
    fig.savefig(out/'paired_effects.png',dpi=170);plt.close(fig)
    extra='''

## Rozszerzona analiza v2

`descriptive_all_metrics.csv`: liczebności, średnia, SD, mediana, kwartyle, min/max; osobno restarty w przypadku i rozrzut średnich przypadków. Paliwo/czas/ekspozycja/CO2/energia/score dla wykonalnych reprezentantów, a sukces/HV/błąd/koszt dla wszystkich uruchomień. `paired_all_metrics.csv` i `case_effects_all_metrics.csv` zachowują pary oraz braki wspólnej wykonalności.

`secondary_statistics.json`: efekty i 95% CI dla czasu, ekspozycji, błędu i kosztu, z osobną rodziną korekty Holma. Trzy główne endpointy w statistics.json pozostają wcześniej ustalone. Bootstrap uwzględnia warstwy zmienności; liczba restartów nie zwiększa liczby jednostek wnioskowania. `departure_day_cluster_sensitivity.json` sprawdza wpływ wspólnej daty środowiska; kilka dat nie zapewnia pełnej niezależności pogody.

`resources.csv`: czas CPU, czas ścienny, próbkowany szczyt RSS procesu, przyrost względem początku fazy oraz liczniki grafu. RSS obejmuje załadowane pola i retencję pamięci; nie jest izolowaną miarą pamięci samego algorytmu. Próbowanie co 50 ms może pominąć krótkie piki.

`graph_resolution_sensitivity.csv`: różnice przy zmianie jednego parametru, drugi stały. `effects_by_variability.csv`: efekty według wcześniej ustalonych klas środowiska; opisowe, bez wybierania klas po wynikach.

![Zbieżność](convergence.png)

![Efekty sparowane](paired_effects.png)

Pełna seria zawiera również osobny benchmark: zmiana populacji przy stałym budżecie i zmiana budżetu przy stałej populacji, trzy powtórzenia, trzy wcześniej określone przypadki. Wyniki: scaling_measurements.csv, scaling_descriptive.csv, scaling_summary.json. To kontrola empirycznego kosztu, nie automatyczny dowód rzędu Big-O. Analiza teoretyczna: COMPLEXITY.md w katalogu programu. Pilotaż nie wykonuje całego benchmarku skalowania.
'''
    with (out/'REPORT.md').open('a',encoding='utf-8') as f:f.write(extra)
