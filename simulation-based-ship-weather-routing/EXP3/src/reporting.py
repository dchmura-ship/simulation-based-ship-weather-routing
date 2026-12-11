"""Raw/aggregate tables, auditable charts and restrained scientific interpretation."""
import csv,time
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from analysis_stats import analyze
from common import ROOT,atomic,read
from model import coordinates
from optimize import objectives

def finalize_timing(root):
    import json
    p=read(root/'progress.json');segments=sorted((root/'progress_history').glob('*.jsonl'))+[root/'progress.jsonl'];history=[json.loads(line) for segment in segments for line in segment.read_text(encoding='utf8').splitlines() if line]
    total=p['active_total_s'];rows=[]
    for i,h in enumerate(history):
        actual=max(0,total-h['active_total_s']);rows.append(dict(snapshot=i,active_s=h['active_total_s'],predicted_remaining_s=h['eta_remaining_s'],actual_remaining_active_s=actual,error_s=h['eta_remaining_s']-actual))
    pd.DataFrame(rows).to_csv(root/'tables/eta_accuracy.csv',index=False)
    atomic(root/'tables/phase_costs.json',p['costs'])
    first=history[0];prediction=first['active_total_s']+first['eta_remaining_s'];phase_sum=sum(v['seconds'] for v in p['costs'].values())
    text=f"# Koszt końcowy i sprawdzenie ETA\n\nAktywny wall time: {total:.2f} s; czas kalendarzowy: {p['calendar_s']:.2f} s; CPU: {p['cpu_total_s']:.2f} s; próbkowany szczyt RSS: {p['sampled_rss_peak_mib']:.1f} MiB.\n\nUkończone wywołania symulatora: {p['completed_simulator_calls']}; zapisane utracone oceny: {p['lost_calls']}. Sumaryczny czas ukończonych faz: {phase_sum:.2f} s; pozostały narzut/wznowienie/praca przerwana: {max(0,total-phase_sum):.2f} s.\n\nPierwsza dostępna prognoza całkowitego czasu aktywnego: {prediction:.2f} s; rzeczywisty: {total:.2f} s; błąd prognozy: {prediction-total:.2f} s. Wszystkie prognozy i retrospektywne błędy: tables/eta_accuracy.csv. Początkowy zakres 0,5–2× jest planistyczny, nie probabilistyczny.\n"
    (root/'COST_REPORT.md').write_text(text,encoding='utf8')

def make_report(root,raw,nominal,store,config,env):
    tables=root/'tables';tables.mkdir(exist_ok=True);plots=root/'plots';plots.mkdir(exist_ok=True)
    analyze(raw,tables,config,nominal)
    fronts=[];reps=[];convergence=[];numerical=[];sens=[];quantization=[]
    for key,o in store.rows('optimization'):
        _,case,restart,method=key.split('/')
        for i,r in enumerate(o['results']): fronts.append(dict(r,case_id=case,restart=restart,method=method,alternative=i))
        for pref,i in o['representatives'].items():reps.append(dict(case_id=case,restart=restart,method=method,preference=pref,alternative=i,scalar_alias=method=='aco'))
        for h in o['history']:convergence.append(dict(h,case_id=case,restart=restart,method=method))
    pd.DataFrame(fronts).to_csv(tables/'nominal_fronts.csv',index=False);pd.DataFrame(reps).to_csv(tables/'representatives.csv',index=False);pd.DataFrame(convergence).to_csv(tables/'optimizer_convergence.csv',index=False)
    if fronts:
        f=pd.DataFrame(fronts);fig,axes=plt.subplots(1,3,figsize=(13,4))
        for method,g in f.groupby('method'):
            for ax,(a,b) in zip(axes,[('fuel_kg','time_s'),('fuel_kg','exposure_s'),('time_s','exposure_s')]):ax.scatter(g[a],g[b],s=12,alpha=.5,label=method);ax.set(xlabel=a,ylabel=b)
        axes[0].legend(fontsize=7);fig.tight_layout();fig.savefig(plots/'nominal_tradeoffs.png',dpi=150);plt.close(fig)
    else:
        fig,ax=plt.subplots(figsize=(8,4));ax.text(.5,.5,'No feasible nominal alternatives\nThis is a result, not a fuel saving.',ha='center',va='center');ax.set_axis_off();fig.savefig(plots/'nominal_tradeoffs.png',dpi=150);plt.close(fig)
    if convergence:
        fig,axs=plt.subplots(1,2,figsize=(12,4));hist=pd.DataFrame(convergence)
        for method,g in hist.groupby('method'):
            for ax,metric in zip(axs,['min_distance_m','best_balanced_score']):
                if metric not in g:continue
                grouped=g.groupby('evaluations')[metric];med=grouped.median();low=grouped.quantile(.25);high=grouped.quantile(.75)
                ax.plot(med.index,med.values,label=method);ax.fill_between(med.index,low.values,high.values,alpha=.15)
        axs[0].axhline(config['simulation']['goal_radius_m'],color='k',ls='--');axs[0].set_ylabel('Best miss distance [m]');axs[1].set_ylabel('Best feasible balanced score')
        for ax in axs:ax.set_xlabel('Total simulator calls, including ACO seed');ax.legend(fontsize=7)
        fig.tight_layout();fig.savefig(plots/'optimization_convergence.png',dpi=150);plt.close(fig)
    # Every unique representative has an archived trajectory and control plot.
    for key,d in store.rows('diagnostics'):
        case=d['case'];tag=key.replace('/','_');tr=np.asarray(d['trace']);controls=np.asarray(d['controls'])
        numeric=dict(case_id=case['case_id'],method=d['method'],restart=d['restart'],coarse_success=d['coarse']['success'],fine_success=d['fine']['success'],endpoint_difference_m=d['endpoint_difference_m'],max_relative=max(d['relative']))
        numeric['pass']=numeric['coarse_success']==numeric['fine_success'] and numeric['max_relative']<=config['simulation']['convergence_relative'] and numeric['endpoint_difference_m']<=config['simulation']['convergence_endpoint_m'];numerical.append(numeric)
        for row in d.get('sensitivity',[]):sens.append(dict(row,case_id=case['case_id'],method=d['method'],restart=d['restart']))
        for row in d.get('quantization',[]):quantization.append(dict(row,case_id=case['case_id'],method=d['method'],restart=d['restart']))
        if not len(tr):continue
        pd.DataFrame(tr,columns=['batch_id','time_s','east_m','north_m','speed_m_s','heading_rad','yaw_rate_rad_s','rudder_rad','power_fraction','hs_m','current_east_m_s','current_north_m_s','wave_from_rad','wave_period_s']).to_csv(tables/(tag+'_trajectory.csv'),index=False)
        fig,axs=plt.subplots(2,2,figsize=(10,6));hours=tr[:,1]/3600
        axs[0,0].step(np.arange(len(controls))*config['simulation']['hold_s']/3600,np.rad2deg(controls[:,0]),where='post');axs[0,0].set_ylabel('Rudder [deg]')
        axs[0,1].step(np.arange(len(controls))*config['simulation']['hold_s']/3600,controls[:,1]*config['model']['max_shaft_w']/1000,where='post');axs[0,1].set_ylabel('Shaft power [kW]')
        axs[1,0].plot(hours,tr[:,4]);axs[1,0].set_ylabel('Through-water speed [m/s]');axs[1,1].plot(hours,np.rad2deg(np.unwrap(tr[:,5])));axs[1,1].set_ylabel('Heading [deg]')
        for ax in axs.flat:ax.set_xlabel('Hours since departure');ax.grid(alpha=.2)
        fig.suptitle(case['case_id']+' / '+d['method']);fig.tight_layout();fig.savefig(plots/(tag+'_controls.png'),dpi=120);plt.close(fig)
        scale,target=coordinates(case);ll=case['start']+tr[:,2:4]/scale;allll=np.vstack([ll,case['start'],case['target']]);lo=allll.min(0)-.04;hi=allll.max(0)+.04
        lon,lat=np.meshgrid(np.linspace(lo[0],hi[0],25),np.linspace(lo[1],hi[1],25));t=np.full(lon.size,case['epoch']);e=env.diagnostics(t,lon.ravel(),lat.ravel());fig,axs=plt.subplots(1,2,figsize=(12,5))
        for ax in axs:
            im=ax.pcolormesh(lon,lat,e['VHM0'].reshape(lon.shape),shading='auto',cmap='Blues');ax.plot(ll[:,0],ll[:,1],color='crimson',lw=1,label='Reference-vessel simulation');ax.scatter(*case['target'],marker='*',c='orange',s=70,label='Target');ax.set(xlabel='Longitude',ylabel='Latitude');ax.set_aspect(1/np.cos(np.deg2rad(case['start'][1])));fig.colorbar(im,ax=ax,label='Hs [m], departure snapshot')
            ais_file=ROOT/'prepared'/case.get('ais_track_file','design_'+case['case_id']+'_ais.csv')
            if ais_file.exists():
                ais=pd.read_csv(ais_file,usecols=['Longitude','Latitude']);ax.plot(ais.Longitude,ais.Latitude,ls=':',color='black',lw=.8,label='Observed AIS (geometry only)')
            ax.legend(fontsize=6,loc='best')
        for ax,u,v,label in [(axs[0],'uo','vo','Currents [m/s]'),(axs[1],'u10','v10','Wind [m/s], context only')]:
            if u in e:
                q=ax.quiver(lon[::3,::3],lat[::3,::3],e[u].reshape(lon.shape)[::3,::3],e[v].reshape(lon.shape)[::3,::3]);ax.quiverkey(q,.8,1.04,1 if u=='uo' else 5,'1 m/s' if u=='uo' else '5 m/s');ax.set_title(label)
        fig.suptitle(case['case_id']+' / '+d['method']+' / '+','.join(d['prefs']),fontsize=10);fig.tight_layout();fig.savefig(plots/(tag+'_map.png'),dpi=120);plt.close(fig)
    pd.DataFrame(numerical,columns=['case_id','method','restart','coarse_success','fine_success','endpoint_difference_m','max_relative','pass']).to_csv(tables/'numerical_convergence.csv',index=False);pd.DataFrame(sens).to_csv(tables/'model_sensitivity.csv',index=False)
    pd.DataFrame(quantization).to_csv(tables/'control_grid_sensitivity.csv',index=False)
    d=pd.DataFrame(raw)
    if not d.empty:
        b=d[d.preference=='balanced'];fig,ax=plt.subplots(figsize=(8,4))
        b.groupby(['level','method']).success.mean().unstack().plot.bar(ax=ax);ax.set(ylabel='Pipeline arrival fraction (descriptive)',ylim=(0,1));fig.tight_layout();fig.savefig(plots/'robustness.png',dpi=150);plt.close(fig)
    costs=store.summary();atomic(tables/'phase_costs.json',costs)
    text=['# Exp3 — wyniki modelu referencyjnego','',f"Przypadki: {len(set(x['case_id'] for x in nominal))}. Pełne dane nominalne w checkpoints.sqlite; wszystkie nowe propozycje w evaluations/*.jsonl.",'','Nie interpretować paliwa niedokończonych rejsów jako oszczędności. Statystyka kosztów używa wyłącznie wspólnie wykonalnych scenariuszy, agregowanych najpierw w restarcie i potem w przypadku. N i braki są w statistics_balanced.json. Jednostka wnioskowania: trasa/statkowy przypadek.','',f"Kontrole numeryczne: {sum(x['pass'] for x in numerical)}/{len(numerical)} spełnia ustalone tolerancje. Nie jest to walidacja fizyczna.",'','Wariant: prądy i referencyjny opór fal dziobowych STAwave-1 wpływają na ruch; Hs² także na ekspozycję. Wymiary i równoważne całkowite Hs są założeniami, bez walidacji fizycznej. VMDR wpływa na sektor oporu, VTM10 służy diagnostyce zakresu; wiatr tylko kontekst map. Model nie zapewnia bezpieczeństwa względem brzegu ani głębokości.','', 'ACO zwraca jedną skalarną alternatywę. Cztery etykiety preferencji nie oznaczają czterech optymalizacji ACO. Puste fronty mają HV=0; HV nie jest liczony dla chmury Monte Carlo.','', 'Nie ma rankingu zwycięzcy. Różnice wymagają omówienia kompromisów czasu, paliwa, ekspozycji, dotarcia oraz budżetu.','', 'Koszt i ETA: progress.json / progress.jsonl, phase_costs.json. Czas raportowania jest doliczony do końcowego checkpointu i progress.json. Zakres ETA to zakres planistyczny 0,5–2×, nie przedział ufności.','', '![Odporność](plots/robustness.png)','![Kompromisy nominalne](plots/nominal_tradeoffs.png)','![Zbieżność](plots/optimization_convergence.png)']
    (root/'REPORT.md').write_text('\n'.join(text),encoding='utf8')
