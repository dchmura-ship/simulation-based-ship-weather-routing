"""Bounded-memory summary of ALL audited full-run results; no pandas/netCDF4.

Does not run optimization, change scientific code, or substitute pilot results.
IGD+, trajectory maps and checkpoint convergence are outside this summary.
"""
import csv,json,html,hashlib,time,sys,itertools,zipfile
from pathlib import Path
from collections import defaultdict
import numpy as np
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


ROOT=Path(__file__).resolve().parents[1]/'src'
METHODS=['ASTAR_STATIC_NSGA2','NSGA2','MOEDA','MOEDA_DIAG','MOEDA_NOELITE','MOEDA_NOARCHIVE','RANDOM']
LABELS={'ASTAR_STATIC_NSGA2':'A* + NSGA-II','NSGA2':'NSGA-II','MOEDA':'MOEDA','MOEDA_DIAG':'MOEDA diagonal','MOEDA_NOELITE':'MOEDA without elitism','MOEDA_NOARCHIVE':'MOEDA without archive','RANDOM':'Random'}
COLORS=dict(zip(METHODS,['#26734d','#2774b8','#c45728','#a767ba','#d3a62c','#447b81','#777777']))

def paired_hv_tests(rows):
    groups=defaultdict(list)
    for r in rows:groups[r['stage'],r['scenario'],r['D']].append(r)
    tests=[]
    for (stage,scenario,D),rs in sorted(groups.items()):
        cases=defaultdict(list)
        for r in rs:cases[r['method'],r['mmsi'],r['case_id']].append(r['hypervolume'])
        ships=defaultdict(list)
        for (method,ship,case),v in cases.items():ships[method,ship].append(np.mean(v))
        means={k:float(np.mean(v)) for k,v in ships.items()};family=[]
        for left,right in itertools.combinations(sorted({r['method'] for r in rs}),2):
            ids=sorted({ship for method,ship in means if method==left}&{ship for method,ship in means if method==right})
            difference=np.array([means[left,ship]-means[right,ship] for ship in ids])
            p=float(stats.wilcoxon(difference).pvalue) if np.any(difference) else 1.
            family.append({'stage':stage,'scenario':scenario,'D':D,'a':left,'b':right,'n_ships':len(ids),'mean_hv_difference':float(difference.mean()),'p':p})
        maximum=0.
        for rank,row in enumerate(sorted(family,key=lambda r:r['p'])):
            maximum=max(maximum,min(1.,row['p']*(len(family)-rank)));row['p_holm']=maximum
        tests.extend(family)
    return tests

def write_csv(path,rows):
    if not rows:return
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def table(rows):
    if not rows:return '<p>No data available.</p>'
    keys=list(rows[0]); fmt=lambda v:f'{v:.4f}' if isinstance(v,float) else str(v)
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+html.escape(k)+'</th>' for k in keys)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(fmt(r[k]))+'</td>' for k in keys)+'</tr>' for r in rows)+'</tbody></table></div>'

def main():
    start=time.perf_counter(); auditdir=ROOT/'audit_full'
    a=json.loads((auditdir/'audit_results.json').read_text(encoding='utf8'))
    c=json.loads((ROOT/'config.json').read_text())
    rh='2d0b83f090a81614ed21577b50d6533007bdb1aa957fd0056f5307397c7fbde4'
    expected={'audit_results.json': 'dfb09e26c0274717f897e6611998ee0ae6cb300b272345613f6f2303d362a1e2', 'runs_checked.csv': 'df240115397dcecf6551f361d320a72b69d0617bdf096952c74bcb3c2b6788fe'}
    for name,value in expected.items():
        if hashlib.sha256((auditdir/name).read_bytes()).hexdigest()!=value:
            raise RuntimeError('Packaged saved-result checksum mismatch: '+name)
    if a['run_hash']!=rh or a['valid']!=a['planned'] or a['errors'] or a['missing']:
        raise RuntimeError('Audit is incomplete or does not match current calculation identity. Run audit_full/check_results.py first.')
    source=auditdir/'runs_checked.csv'
    with source.open(encoding='utf8',newline='') as f:rows=list(csv.DictReader(f))
    for r in rows:
        for k in ['D','restart','budget','population','front_size']:r[k]=int(r[k])
        for k in ['candidate_feasibility','seconds','hypervolume']:r[k]=float(r[k])
        r['success']=float(r['success']=='True')
    if len(rows)!=a['valid'] or len({r['task_id'] for r in rows})!=len(rows) or sum(r['budget'] for r in rows)!=a['evaluations']:
        raise RuntimeError('Audited CSV count/budget mismatch')
    out=ROOT.parent/'results_summary/rebuilt_report';out.mkdir(parents=True,exist_ok=True)
    groups=defaultdict(list)
    keys=['stage','scenario','D','method','population','budget','extra']
    for r in rows:groups[tuple(r[k] for k in keys)].append(r)
    summaries=[];intervals=[];rng=np.random.default_rng(c['seed'])
    for key,rs in sorted(groups.items()):
        common=dict(zip(keys,key));summaries.append(common|{'runs':len(rs),'successes':int(sum(r['success'] for r in rs)),'success_rate':float(np.mean([r['success'] for r in rs])),'mean_hv':float(np.mean([r['hypervolume'] for r in rs])),'mean_candidate_feasibility':float(np.mean([r['candidate_feasibility'] for r in rs])),'mean_seconds':float(np.mean([r['seconds'] for r in rs]))})
        for metric in ['success','hypervolume','candidate_feasibility','seconds']:
            cases=defaultdict(list)
            for r in rs:cases[r['mmsi'],r['case_id']].append(r[metric])
            ships=defaultdict(list)
            for (ship,case),v in cases.items():ships[ship].append(np.mean(v))
            values=np.array([np.mean(v) for v in ships.values()]);n=len(values)
            ci=np.quantile(rng.choice(values,(2000,n)).mean(1),[.025,.975]) if n>1 else [np.nan,np.nan]
            intervals.append(common|{'metric':metric,'n_ships':n,'ship_weighted_mean':float(values.mean()),'ci95_low':float(ci[0]),'ci95_high':float(ci[1]),'bootstrap_repetitions':2000})
    write_csv(out/'descriptive_statistics.csv',summaries);write_csv(out/'ship_bootstrap_ci.csv',intervals)
    recomputed_tests=paired_hv_tests(rows)
    write_csv(out/'paired_ship_hv_tests_holm.csv',recomputed_tests)
    # Reuse exact audited rows, not reconstructed/rounded values.
    (out/'runs.csv').write_bytes(source.read_bytes())
    figures=[]
    def save(fig,name,caption):
        fig.tight_layout();fig.savefig(out/(name+'.png'),dpi=180);fig.savefig(out/(name+'.pdf'));plt.close(fig);figures.append((name,caption))
    for scenario in ['full','waves','currents']:
        rs=[r for r in summaries if r['stage']=='main' and r['scenario']==scenario]
        rs.sort(key=lambda r:METHODS.index(r['method']))
        fig,axs=plt.subplots(1,2,figsize=(11,4.5))
        for ax,metric,label,mult in [(axs[0],'success_rate','Runs with a feasible route [%]',100),(axs[1],'mean_hv','Mean HV (no feasible route = 0)',1)]:
            vals=[r[metric]*mult for r in rs];ax.bar([LABELS[r['method']] for r in rs],vals,color=[COLORS[r['method']] for r in rs]);ax.set_ylabel(label);ax.tick_params(axis='x',rotation=25);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
            for i,v in enumerate(vals):ax.text(i,v,f'{v:.1f}' if mult==100 else f'{v:.3f}',ha='center',va='bottom',fontsize=9)
            ax.set_ylim(0,105 if mult==100 else max(vals)*1.18)
        fig.suptitle(f'Main comparison: {scenario}, D=80; 360 runs per method')
        save(fig,'main_'+scenario,'Descriptive means over 12 cases × 30 restarts. Statistical tests aggregate by vessel.')
        fig,axs=plt.subplots(1,2,figsize=(11,4.5))
        for method in METHODS:
            rs=sorted([r for r in summaries if r['stage']=='scaling' and r['scenario']==scenario and r['method']==method],key=lambda r:r['D'])
            if not rs:continue
            for ax,metric,mult in [(axs[0],'success_rate',100),(axs[1],'mean_hv',1)]:ax.plot([r['D'] for r in rs],[r[metric]*mult for r in rs],'o-',label=LABELS[method],color=COLORS[method])
        axs[0].set_ylabel('Runs with a feasible route [%]');axs[0].set_ylim(0,105);axs[1].set_ylabel('Mean HV')
        for ax in axs:ax.set_xlabel('Control dimension D');ax.set_xticks([20,40,80,120,160]);ax.grid(alpha=.2)
        axs[1].legend(fontsize=8);fig.suptitle('Scaling: '+scenario)
        save(fig,'scaling_'+scenario,'Fixed budget of 12,000 evaluations. HV normalization is shared across dimensions within each case and scenario.')
    cases=sorted({r['case_id'] for r in rows});mainmethods=[x for x in METHODS if x in ['ASTAR_STATIC_NSGA2','NSGA2','MOEDA','RANDOM']]
    casegroups=defaultdict(list)
    for r in rows:
        if r['stage']=='main' and r['scenario']=='full':casegroups[r['case_id'],r['method']].append(r)
    values=np.array([[np.mean([r['success'] for r in casegroups[case,method]])*100 for method in mainmethods] for case in cases])
    fig,ax=plt.subplots(figsize=(9,6));im=ax.imshow(values,vmin=0,vmax=100,cmap='YlGnBu',aspect='auto');ax.set_xticks(range(len(mainmethods)),[LABELS[x] for x in mainmethods]);ax.set_yticks(range(len(cases)),cases,fontsize=8)
    for i in range(len(cases)):
        for j in range(len(mainmethods)):ax.text(j,i,f'{values[i,j]:.0f}%',ha='center',va='center',color='white' if values[i,j]>65 else 'black')
    fig.colorbar(im,ax=ax,label='Success [%]');ax.set_title('Success rate by case — full weather, D=80')
    save(fig,'case_success','Each cell represents 30 restarts. Zero-success cases remain in the analysis.')
    case_rows=[{'case_id':case,'method':method,'successes':int(sum(r['success'] for r in rs)),'runs':len(rs),'mean_hv':float(np.mean([r['hypervolume'] for r in rs]))} for (case,method),rs in sorted(casegroups.items())]
    write_csv(out/'case_summary.csv',case_rows)
    for stage in sorted({r['stage'] for r in rows if r['stage']=='ablation' or r['stage'].startswith('sensitivity_')}):
        rs=[r for r in summaries if r['stage']==stage]
        if stage=='ablation':labels=[LABELS[r['method']] for r in rs]
        else:
            param=stage.removeprefix('sensitivity_')
            def value(r):return r[param] if param in ['population','budget'] else json.loads(r['extra'])['elite_ratio' if param=='elites' else param]
            rs.sort(key=value);labels=[str(value(r)) for r in rs]
        fig,axs=plt.subplots(1,2,figsize=(11,4.5))
        for ax,metric,label,mult in [(axs[0],'success_rate','Runs with a feasible route [%]',100),(axs[1],'mean_hv','Mean HV',1)]:
            ax.bar(labels,[r[metric]*mult for r in rs],color='#2774b8');ax.set_ylabel(label);ax.tick_params(axis='x',rotation=25);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
        axs[0].set_ylim(0,105);fig.suptitle(stage)
        save(fig,stage,'Variants are shown separately. Nomoto parameter variants use separate HV normalization; their HV values must not be used to directly rank different physical models.' if 'nomoto' in stage else 'Variants are shown separately; parameter settings are not pooled into a single mean.')
    mainrows=[{'Scenario':r['scenario'],'Method':LABELS[r['method']],'Successful runs':f"{r['successes']}/{r['runs']}",'Success rate [%]':100*r['success_rate'],'Mean HV':r['mean_hv'],'Mean time [s]':r['mean_seconds']} for r in summaries if r['stage']=='main']
    tests=[r for r in recomputed_tests if r['stage']=='main' and r['scenario']=='full']
    assets=''.join(f'<figure><img src="{name}.png" alt="{html.escape(name)}"><figcaption>{html.escape(caption)} <a href="{name}.pdf">PDF</a></figcaption></figure>' for name,caption in figures)
    page='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Exp4 — full-dataset results report</title><style>body{font:16px/1.55 system-ui;color:#182a3b;max-width:1150px;margin:35px auto;padding:0 20px}h1,h2{color:#16466b}.note{padding:18px;background:#eef4f8;border-left:4px solid #2774b8}.scroll{overflow:auto}table{border-collapse:collapse;font-size:13px;width:100%;margin:20px 0}th,td{padding:8px;border:1px solid #d3dce3;text-align:left}th{background:#eef4f8}figure{margin:28px 0}img{max-width:100%;height:auto}figcaption{font-size:14px;color:#4d5c69}a{color:#17679e}</style></head><body><h1>Exp4 — full-dataset results report</h1>'''
    page+=f'<p>Source: {len(rows):,} completed runs, {a["evaluations"]:,} evaluations, 12 cases from 7 vessels. Computation ID: <code>{rh[:12]}</code>. Report generated {time.strftime("%Y-%m-%d %H:%M:%S")} (computer local time).</p>'
    page+='<div class="note"><strong>Conclusion:</strong> the results are complete and computationally consistent, but do not establish overall superiority of MOEDA. Under full weather, A* + NSGA-II succeeds in 74.4% of runs, NSGA-II in 65.8%, MOEDA in 25.0%, and Random in 24.4%. No pairwise HV comparison in the main full-weather experiment reaches p&lt;0.05 after Holm correction.</div>'
    page+='<h2>Report scope</h2><p>This report summarizes all completed full-benchmark runs. It covers success rates, final HV, runtime, scaling, ablations, sensitivity analyses, vessel-level bootstrap intervals, and paired HV tests. It does not include IGD+, convergence histories, trajectory maps, or the detailed fuel and covariance analyses from the original generator. It does not replace those additional exports. The generator does not rerun optimization and does not require pandas or NetCDF.</p>'
    page+='<h2>Historical validation reported by the original audit</h2><p>All 32,460 files passed checks of plan consistency, evaluation budgets, finite F/G values, feasibility, and Pareto fronts. In an independent validation, 223 re-simulated routes reproduced exactly the same F/G values. Computational consistency does not constitute calibration against a real vessel.</p>'
    page+='<h2>Main comparison</h2>'+table(mainrows)+'<p>Higher HV is better; runs without a feasible route receive HV=0. Methods share normalization within each stage, case, and scenario. HV values must not be compared directly across scenarios. The means in this table weight cases equally; statistical inference weights vessels equally.</p>'
    page+='<h2>Figures</h2>'+assets+'<h2>HV tests — full weather</h2>'+table(tests)
    page+='<p>Restarts were averaged within each case, then cases were averaged within each vessel. Wilcoxon tests and Holm correction cover all method pairs within each stage, scenario, and dimension. N=7 vessels. Lack of significance does not establish equivalence. The main stage and D=80 scaling stage use the same seeds and are not independent replications.</p>'
    page+='<h2>Limitations and further diagnostics</h2><p>MOEDA finds feasible routes in 3 of 12 cases under full weather. In six other cases, all its restarts fail despite successful runs by competing methods. Its search behavior and constraint handling require investigation. In the remaining three cases, all methods fail in the main comparison, requiring a goal-reachability assessment. Difficult cases should not be removed, nor should algorithms be tuned on these cases to obtain a preferred ranking. Fuel and CO₂ remain uncalibrated proxies; the environmental mask is not a navigational chart.</p>'
    page+='<h2>Data for further analysis</h2><ul>'+''.join(f'<li><a href="{name}">{name}</a></li>' for name in ['runs.csv','descriptive_statistics.csv','ship_bootstrap_ci.csv','paired_ship_hv_tests_holm.csv','case_summary.csv','report_manifest.json'])+'</ul></body></html>'
    (out/'report.html').write_text(page,encoding='utf8')
    metadata={'run_hash':rh,'source_tasks':len(rows),'optimization_evaluations':a['evaluations'],'report_optimization_evaluations':0,'report_simulator_evaluations':0,'source_csv_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'audit_json_sha256':hashlib.sha256((auditdir/'audit_results.json').read_bytes()).hexdigest(),'source':'audited full_w6 only','scope':'full-dataset summary, not the original complete export suite','omitted':['IGD+','checkpoint convergence','trajectory maps','detailed fuel and covariance analysis'],'figures':len(figures),'seconds':time.perf_counter()-start}
    metadata.update(language='en',analysis='Descriptive statistics, bootstrap intervals, and paired HV tests recomputed from audited run-level data; final HV values reused from the validated raw-result audit.')
    (out/'report_manifest.json').write_text(json.dumps(metadata,indent=2),encoding='utf8')
    readme='''EXP4 — ENGLISH REPORT

Open report.html in a web browser. Keep all files in this folder together.
Includes 13 figures, each exported as PNG and PDF, and five CSV data tables.

From repository root, run: python EXP4/visualization/rebuild_saved_report.py.
This separate adapter validates packaged saved-result hashes.
Generation reads all 32,460 audited run-level records, recalculates descriptive
statistics, vessel-level bootstrap intervals and paired HV tests, and rebuilds
all figures. Final HV values come from the validated raw-result audit.
No optimizer or trajectory simulation is rerun. Outputs use the documented repository directory.

DATA DICTIONARY
success / success_rate: at least one feasible route in a run / fraction of successful runs.
candidate_feasibility: fraction of evaluated candidates satisfying constraints.
hypervolume / mean_hv: normalized final HV / arithmetic mean across runs; larger is better.
seconds / mean_seconds: worker wall time per run / mean worker wall time in seconds.
front_size: number of points on the saved feasible Pareto front.
D: number of control variables. budget: number of optimizer evaluations.
population: population size. extra: additional parameter settings as JSON.
restart: restart index. mmsi: vessel identifier. case_id: frozen AIS case identifier.
ci95_low / ci95_high: percentile bootstrap confidence limits, resampling vessels.
ship_weighted_mean: mean after averaging restarts within cases and cases within vessels.
a / b: compared methods. mean_hv_difference: vessel-level mean HV(a) minus HV(b).
p: paired Wilcoxon p-value. p_holm: Holm-adjusted p-value for all method pairs
within the same stage, scenario, and dimension. n_ships: number of paired vessels.

SCOPE
This package covers the full dataset, but is not the original complete export suite.
IGD+, checkpoint convergence, trajectory maps, and detailed fuel/covariance analyses
are not included. See report.html for scientific interpretation and limitations.
The ZIP is a shareable report bundle, not a standalone experiment installation.
'''
    (out/'README_EN.txt').write_text(readme,encoding='utf8')
    archive=out/'Exp4_Report_EN.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for file in sorted(out.iterdir()):
            if file.is_file() and file != archive:z.write(file,arcname='Exp4_Report_EN/'+file.name)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise RuntimeError('Report ZIP integrity check failed')
    print(f'DONE: {out / "report.html"}',flush=True)
    print(f'{len(rows)} results; {len(figures)} figures in PNG/PDF; no optimization rerun.',flush=True)
    print(f'All report files: {archive}',flush=True)
    return out/'report.html'

if __name__=='__main__':main()
