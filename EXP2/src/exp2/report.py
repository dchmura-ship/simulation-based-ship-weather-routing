"""Descriptive/pairwise reports; cases/vessels, never restarts, are inference units."""
from pathlib import Path
import itertools
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .common import read_json,write_json,Frame
from .environment import Environment

def paired_inference(values,replicates,seed,strata=None):
    a=np.asarray(values,float);mask=np.isfinite(a);a=a[mask];n=len(a)
    groups=np.asarray(strata)[mask] if strata is not None else np.full(n,'all')
    if not n:return dict(n_cases=0,mean_difference=None,ci95=None,p_value=None)
    mean=float(a.mean())
    if n<3:return dict(n_cases=n,mean_difference=mean,ci95=None,p_value=None,note='Too few independent cases for reported inference')
    rng=np.random.default_rng(seed);boot=np.zeros(replicates)
    for group in np.unique(groups):
        part=a[groups==group];boot+=rng.choice(part,(replicates,len(part)),replace=True).sum(axis=1)
    boot/=n
    if n<=16:
        signs=np.array(list(itertools.product([-1,1],repeat=n)))
        p=float(np.mean(np.abs((signs*a).mean(1))>=abs(mean)-1e-12))
    else:
        signs=rng.choice([-1,1],(replicates,n));p=float((1+np.sum(np.abs((signs*a).mean(1))>=abs(mean)))/(replicates+1))
    sd=float(a.std(ddof=1))
    return dict(n_cases=n,mean_difference=mean,median_difference=float(np.median(a)),paired_standardized_mean_difference=mean/sd if sd>0 else None,positive_cases=int((a>0).sum()),negative_cases=int((a<0).sum()),zero_cases=int((a==0).sum()),ci95=np.quantile(boot,[.025,.975]).tolist(),p_value=p,test='two-sided paired sign-flip; symmetry/exchangeability assumption',bootstrap='resample vessels within fixed variability strata after within-case restart averaging')

def holm(items):
    valid=sorted([(k,v['p_value']) for k,v in items.items() if v['p_value'] is not None],key=lambda x:x[1]);last=0.
    for i,(k,p) in enumerate(valid):
        last=max(last,min(1.,p*(len(valid)-i)));items[k]['p_holm']=last
    return items

def plot_case(folder,summary,config,env):
    case=summary['case'];frame=Frame(case['start'],case['target']);graphs=read_json(folder/'graphs.json')
    ais=pd.read_csv(folder/'ais.csv');epoch=case['epoch']
    ll=frame.geo([[0,-case['corridor_half_width_m']],[0,case['corridor_half_width_m']],[frame.length,-case['corridor_half_width_m']],[frame.length,case['corridor_half_width_m']]])
    x=np.linspace(ll[:,0].min(),ll[:,0].max(),70);y=np.linspace(ll[:,1].min(),ll[:,1].max(),50);xx,yy=np.meshgrid(x,y)
    fields=env.at(epoch,np.column_stack((xx.ravel(),yy.ravel()))).reshape(len(y),len(x),3)
    fig,ax=plt.subplots(figsize=(10,6),layout='constrained')
    im=ax.pcolormesh(x,y,fields[:,:,0],shading='auto',cmap='Blues');fig.colorbar(im,ax=ax,label='Significant wave height [m]',shrink=.75)
    q=ax.quiver(xx[::7,::7],yy[::7,::7],fields[::7,::7,1],fields[::7,::7,2],scale=4,color='.4',alpha=.65)
    ax.quiverkey(q,.15,.10,.2,'0.2 m/s',labelpos='S')
    ax.plot(ais.Longitude,ais.Latitude,color='black',lw=1.2,alpha=.6,label='AIS (observation only)')
    for dynamic,color in [(False,'darkorange'),(True,'royalblue')]:
        g=next((g for g in graphs if g['dynamic']==dynamic and g['spacing_requested_m']==config['graph']['seed_spacing_m'] and g['time_bin_s']==config['graph']['seed_time_bin_s']),None)
        if g and 'simulation' in g:
            t=np.array(g['simulation']['track']);ax.plot(t[:,1],t[:,2],color=color,lw=1.5,label=('Dynamic' if dynamic else 'Static')+' A* controls')
            gp=np.array(g['lonlat_path']);ax.plot(gp[:,0],gp[:,1],color=color,ls=':',lw=1,alpha=.6)
    first_seed=min(r['seed'] for r in summary['runs'])
    fig2=plt.figure(figsize=(8,6),layout='constrained');a3=fig2.add_subplot(111,projection='3d')
    for seeded,color in [(False,'purple'),(True,'green')]:
        desc=next(r for r in summary['runs'] if r['seed']==first_seed and r['seeded']==seeded);r=read_json(folder/desc['file'])
        t=np.array(r['representative_track']);ax.plot(t[:,1],t[:,2],color=color,lw=1.3,label=f"NSGA-II {'seeded' if seeded else 'random'}, seed {first_seed}")
        f=np.array(r['front'])
        if len(f):a3.scatter(f[:,0],f[:,1]/3600,f[:,2]/3600,color=color,label='seeded' if seeded else 'random',s=25)
    a3.set(xlabel='Model fuel [kg]',ylabel='Time [h]',zlabel='Exposure [h]',title=f'Feasible fronts, seed {first_seed}; reference vessel')
    if a3.collections:a3.legend()
    fig2.savefig(folder/'fronts.png',dpi=160);plt.close(fig2)
    ax.scatter([case['start'][0],case['target'][0]],[case['start'][1],case['target'][1]],c=['black','red'],marker='x',s=50)
    ax.set(xlabel='Longitude [degrees E]',ylabel='Latitude [degrees N]',title=f"{case['case_id']} | {case['start_utc']}\nReference vessel; wave/current background at departure")
    ax.set_aspect(1/np.cos(np.deg2rad(np.mean(y))));ax.legend(fontsize=7,loc='best')
    fig.savefig(folder/'routes.png',dpi=160);plt.close(fig)
    series=case['environment_series'];t=pd.to_datetime(series['utc'],format='ISO8601',utc=True);mean=np.array(series['mean']);mn=np.array(series['minimum']);mx=np.array(series['maximum'])
    fig,axes=plt.subplots(2,1,figsize=(10,6),layout='constrained',sharex=True)
    axes[0].plot(t,mean[:,0],label='mean Hs');axes[0].fill_between(t,mn[:,0],mx[:,0],alpha=.2,label='spatial min-max');axes[0].set_ylabel('Wave height [m]');axes[0].legend()
    for i,label in [(1,'u east'),(2,'v north')]:axes[1].plot(t,mean[:,i],label=label)
    axes[1].set(xlabel='UTC',ylabel='Current [m/s]');axes[1].legend();axes[0].set_title('Fixed corridor stencil; complete simulation horizon')
    fig.savefig(folder/'environment_time.png',dpi=160);plt.close(fig)

def report(out):
    out=Path(out);config=read_json(out/'config.json');summary=read_json(out/'summary.json');env=Environment(config)
    rows=[];graph_rows=[];differences=[];case_summaries=[]
    for case_id in summary['cases']:
        folder=out/case_id;s=read_json(folder/'case_summary.json');case=s['case'];case_summaries.append(s)
        graphs=read_json(folder/'graphs.json')
        for g in graphs:
            sim=g.get('simulation');graph_rows.append(dict(case_id=case_id,mmsi=case['mmsi'],spacing_m=g['spacing_requested_m'],time_bin_s=g['time_bin_s'],dynamic=g['dynamic'],graph_status=g['status'],converted_status=g['converted_status'],feasible=sim['feasible'] if sim else False,fuel_kg=sim['F'][0] if sim else None,time_s=sim['F'][1] if sim else None,exposure_s=sim['F'][2] if sim else None,final_error_m=sim['final_error_m'] if sim else None,reason=sim['reason'] if sim else g['status'],search_s=g['search_s'],conversion_s=g['conversion_s'],evaluation_s=g['evaluation_s'],expanded=g['expanded']))
        for spacing,tb in sorted(set((g['spacing_requested_m'],g['time_bin_s']) for g in graphs)):
            pair=[next(g for g in graphs if g['spacing_requested_m']==spacing and g['time_bin_s']==tb and g['dynamic']==b) for b in [False,True]]
            if all('simulation' in g for g in pair):
                a,b=pair;dist=cdist(np.array(a['local_path']),np.array(b['local_path']));haus=max(dist.min(0).max(),dist.min(1).max())
                differences.append(dict(case_id=case_id,spacing_m=spacing,time_bin_s=tb,vertex_hausdorff_m=float(haus),fuel_delta_kg=b['simulation']['F'][0]-a['simulation']['F'][0],time_delta_s=b['simulation']['F'][1]-a['simulation']['F'][1],exposure_delta_s=b['simulation']['F'][2]-a['simulation']['F'][2],both_feasible=a['simulation']['feasible'] and b['simulation']['feasible']))
        for desc in s['runs']:
            r=read_json(folder/desc['file']);best=r['best']
            rows.append(dict(case_id=case_id,mmsi=case['mmsi'],variability_group=case['variability_group'],variability_rms=case['variability_rms'],seed=r['seed'],seeded=r['seeded'],seed_available=s['seed_available'],fallback=r['fallback'],success=int(r['successful_run']),hv=r['hv'],fuel_kg=best['F'][0],time_s=best['F'][1],exposure_s=best['F'][2],final_error_m=best['final_error_m'],representative_feasible=best['feasible'],reason=best['reason'],optimizer_s=r['optimizer_s'],procedure_s=r['procedure_s'],simulator_calls=r['actual_simulator_calls'],validation_calls=r['postprocessing_simulator_calls']))
        plot_case(folder,s,config,env)
    df=pd.DataFrame(rows);df.to_csv(out/'runs.csv',index=False);pd.DataFrame(graph_rows).to_csv(out/'graphs.csv',index=False);pd.DataFrame(differences).to_csv(out/'graph_paired_differences.csv',index=False)
    paired=[]
    for (case_id,seed),g in df.groupby(['case_id','seed']):
        a=g[~g.seeded].iloc[0];b=g[g.seeded].iloc[0];both=bool(a.representative_feasible and b.representative_feasible)
        paired.append(dict(case_id=case_id,mmsi=int(a.mmsi),seed=int(seed),seed_available=bool(a.seed_available),success=float(b.success-a.success),hv=float(b.hv-a.hv),final_error_m=float(b.final_error_m-a.final_error_m),fuel_all=float(b.fuel_kg-a.fuel_kg),fuel_common_feasible=float(b.fuel_kg-a.fuel_kg) if both else None,both_feasible=both,procedure_s=float(b.procedure_s-a.procedure_s)))
    pairs=pd.DataFrame(paired);pairs.to_csv(out/'paired_restarts.csv',index=False)
    effects=pairs.groupby(['case_id','mmsi'])[['success','hv','final_error_m','fuel_all','fuel_common_feasible','procedure_s']].mean().reset_index();effects.to_csv(out/'paired_case_effects.csv',index=False)
    analysis=config['analysis'];group_map={s['case']['case_id']:s['case']['variability_group'] for s in case_summaries}
    stats={col:paired_inference(effects[col],analysis['bootstrap_replicates'],analysis['bootstrap_seed'],effects.case_id.map(group_map)) for col in analysis['formal_endpoints']};stats=holm(stats)
    write_json(out/'statistics.json',dict(primary=stats,direction='seeded minus random',unit='one independent vessel/case; restart means within case',fuel_common_subset_pairs=int(pairs.both_feasible.sum()),total_pairs=len(pairs),pilot_exploratory=True if summary['mode']!='full' else False))
    available=pairs[pairs.seed_available]
    available.groupby(['case_id','mmsi'])[['success','hv','final_error_m','fuel_common_feasible']].mean().to_csv(out/'seed_available_case_effects.csv')
    df.groupby('seeded').agg(runs=('success','size'),successful_runs=('success','sum'),success_rate=('success','mean'),mean_hv=('hv','mean'),mean_final_error_m=('final_error_m','mean'),mean_procedure_s=('procedure_s','mean')).to_csv(out/'descriptive_summary.csv')
    lines=['# Exp 2 — wyniki modelu referencyjnego','',f"Tryb: **{summary['mode']}**. Przypadki: **{len(summary['cases'])}**. Faktyczne wywołania symulatora (optymalizacja + diagnostyka + weryfikacja): **{summary['actual_simulator_calls']}**.",'',f"Kontrola techniczna: **{summary['technical_pass']}**. Gotowość do interpretacji jako zweryfikowane paliwo rzeczywistych jednostek: **nie**.",'','Paliwo jest wynikiem jawnego modelu referencyjnego. Brak kalibracji kadłuba i napędu; porównanie dotyczy algorytmów na wspólnych rzeczywistych polach środowiskowych. AIS po starcie służy wyłącznie do map, wyboru końca odcinka i kontroli danych. Algorytmy nie otrzymują dalszej trajektorii.','', '## Wyniki i statystyka','', 'W plikach runs.csv i graphs.csv: surowe cele, wykonalność, błędy, przyczyny, czasy. W statistics.json: efekty sparowane, przedziały ufności i korekta Holma. Restarty agregowane w przypadku; przypadki pochodzą z różnych MMSI. Paliwo na wspólnym podzbiorze feasible: paired_restarts.csv / paired_case_effects.csv. Przy 3–5 statkach wnioskowanie jest eksploracyjne.','',f"Pary z feasible w obu metodach: **{int(pairs.both_feasible.sum())}/{len(pairs)}**. Pusty front HV=0; HV tylko dla feasible, bez obcinania celów. Normalizacja wspólna według limitów modelu i środowiska, zapisana w każdym wyniku.",'','## Porównanie grafów','', 'graph_paired_differences.csv zawiera różnice dynamiczne minus statyczne przy stałych parametrach. vertex_hausdorff_m jest odległością zbiorów węzłów, nie dokładną odległością Hausdorffa ciągłych krzywych. Wykonalność dotyczy wspólnego symulatora po konwersji, a nie samej ścieżki grafowej. Koszt grafu jest przybliżeniem quasi-stacjonarnym; raportowane cele końcowe pochodzą z symulatora.','', '## Koszt obliczeń','', 'optimizer_s obejmuje rzeczywisty budżet NSGA-II z populacją początkową i oceną seeda. procedure_s konserwatywnie dolicza pełen koszt dynamicznego grafu i konwersji dla wariantu seeded. Faktycznie graf jest liczony raz na przypadek/konfigurację, a wspólny czas i oceny diagnostyczne zapisano oddzielnie. Rejestr ledger w każdym JSON pozwala sprawdzić liczbę wywołań. Dodatkowa ocena reprezentanta i kontrola mniejszego dt są poza budżetem optymalizacji, jawnie policzone.','', '## Mapy i fronty','']
    for s in case_summaries:
        k=s['case']['case_id'];lines.extend([f"### {k} — zmienność {s['case']['variability_group']}",'',f'![Trasy]({k}/routes.png)','',f'![Fronty]({k}/fronts.png)','',f'![Środowisko]({k}/environment_time.png)',''])
    lines+=['## Ograniczenia','']+['- '+s for s in summary['limitations']]
    (out/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    from .extended_report import extended_report
    extended_report(out,config,summary,case_summaries)
