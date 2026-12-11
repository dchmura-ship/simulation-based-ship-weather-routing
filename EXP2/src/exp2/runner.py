import time
import platform
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
from .common import read_json,write_json,fingerprint,sha256,Frame
from .environment import Environment
from .graph import search
from .model import convert_path,simulate
from .optimize import run
from .tests import run_tests
from .checkpoints import Jobs

def code_hashes():
    root=Path(__file__).resolve().parents[1]
    files=sorted((root/'exp2').glob('*.py'))+[root/'main.py',root/'bootstrap_local.py']
    return {str(p.relative_to(root)):sha256(p) for p in files}

def convergence(genome,case,env,config,primary):
    result=simulate(genome,case,env,config,dt=config['simulation']['verification_dt_s'],record=True)
    a=np.array(primary['F']);b=np.array(result['F']);relative=float(np.max(np.abs(a-b)/np.maximum(np.abs(b),1.)))
    endpoint=abs(primary['final_error_m']-result['final_error_m'])
    passed=primary['feasible']==result['feasible'] and primary['reason']==result['reason'] and relative<=config['simulation']['convergence_objective_rtol'] and endpoint<=config['simulation']['convergence_endpoint_m']
    return dict(passed=bool(passed),relative_objective_difference=relative,endpoint_error_difference_m=endpoint,result=result)

def graph_job(case,env,config,spacing,tb,dynamic):
    p=search(case,env,config,spacing,tb,dynamic);start=time.perf_counter();genome=convert_path(p,config,case);p['conversion_s']=time.perf_counter()-start
    p['simulator_calls']=0;p['evaluation_s']=p['verification_s']=0.
    if genome is None:p['converted_status']='graph_no_path';return p
    t=time.perf_counter();r=simulate(genome,case,env,config,record=True);p['evaluation_s']=time.perf_counter()-t
    p.update(simulation=r,genome=genome.tolist(),converted_status='feasible' if r['feasible'] else 'graph_control_miss',conversion_policy='Linear common-station resampling; no moving-average smoothing')
    t=time.perf_counter();p['integration_check']=convergence(genome,case,env,config,r);p['verification_s']=time.perf_counter()-t;p['simulator_calls']=2
    return p

def nsga_job(case,env,config,seed,genome,seeded,pop,budget,seed_pipeline_s,progress=None):
    r=run(case,env,config,seed,genome,seeded,pop,budget,progress=progress)
    start=time.perf_counter();record=simulate(r['best_genome'],case,env,config,record=True)
    r['integration_check']=convergence(r['best_genome'],case,env,config,record)
    r['representative_track']=record['track'];r['postprocessing_simulator_calls']=2;r['postprocessing_s']=time.perf_counter()-start
    r['procedure_s']=r['optimizer_s']+(seed_pipeline_s if seeded else 0.)
    r['procedure_cost_note']='Full seed search/conversion/diagnostic evaluation charged per seeded run for cold-start comparison; actually computed once per case/config. Warm/amortized costs reported separately.'
    if progress:progress(budget+2,budget+2)
    return r

def signature(config,prepared):
    return dict(configuration_sha256=fingerprint(config),code_sha256=code_hashes(),manifest_sha256=sha256(prepared/'manifest.json'))

def execute(config,prepared,mode,out=None,resume=False):
    started=time.perf_counter();manifest=read_json(prepared/'manifest.json');sig=signature(config,prepared)
    if not manifest['ready'] or manifest['configuration_sha256']!=fingerprint(config):raise ValueError('Prepared manifest missing/stale: run prepare')
    gate_path=prepared/'pilot_gate.json'
    if mode=='full':
        gate=read_json(gate_path) if gate_path.exists() else {}
        if not gate.get('technical_pass') or any(gate.get(k)!=v for k,v in sig.items()):raise ValueError('Valid pilot gate required before full run')
    if out is None:out=prepared.parent/'runs'/(mode+'_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    if resume:
        prior=read_json(out/'provenance.json')
        if prior['mode']!=mode or any(prior.get(k)!=v for k,v in sig.items()):raise ValueError('Resume refused: code/config/manifest mismatch')
    else:
        out.mkdir(parents=True,exist_ok=False);write_json(out/'provenance.json',dict(mode=mode,**sig,python=platform.python_version(),platform=platform.platform(),scientific_scope='Uncalibrated reference vessel / actual AIS and CMEMS'))
        write_json(out/'config.json',config);write_json(out/'manifest.json',manifest)
    jobs=Jobs(out,fingerprint(dict(mode=mode,**sig)))
    tests=run_tests(out/'validation');load_start=time.perf_counter();env=Environment(config);env_s=time.perf_counter()-load_start
    for k in ['waves','currents']:
        if env.metadata[k]['sha256']!=manifest['environment_sha256'][k]:raise ValueError('Environment source hash mismatch')
    write_json(out/'environment_audit.json',env.metadata)
    cases=manifest['cases'] if mode=='full' else [c for c in manifest['cases'] if c['case_id'] in manifest['pilot_case_ids']]
    val=config['validation'];pop=config['optimization']['full_population'] if mode=='full' else val['pilot_population']
    budget=config['optimization']['full_budget'] if mode=='full' else val['pilot_budget'];seeds=config['optimization']['full_seeds'] if mode=='full' else val['pilot_seeds']
    spacings=config['graph']['spacing_m'];bins=config['graph']['time_bin_s']
    case_results=[];checks=[];actual_calls=0
    try:
        for case in cases:
            name=case['case_id'];folder=out/name;folder.mkdir(exist_ok=True);print('CASE',name,flush=True)
            track=prepared/case['ais_track_file']
            if sha256(track)!=case['ais_track_sha256']:raise ValueError('AIS track integrity failure')
            (folder/'ais.csv').write_bytes(track.read_bytes());env.coverage(Frame(case['start'],case['target']),case,config['selection']['coverage_spacing_m'])
            graphs=[];genome=None;seed_pipeline_s=0.;shared_graph_s=0.;graph_calls=0
            for spacing in spacings:
                for tb in bins:
                    for dynamic in [False,True]:
                        key=f'{name}/graph_{int(spacing)}_{int(tb)}_{int(dynamic)}.json';print(' GRAPH',key,flush=True)
                        g=jobs.do(key,lambda:graph_job(case,env,config,spacing,tb,dynamic));graphs.append(g)
                        actual_calls+=g['simulator_calls'];graph_calls+=g['simulator_calls']
                        if 'integration_check' in g:checks.append(g['integration_check']['passed'])
                        total=g['search_s']+g['conversion_s']+g['evaluation_s'];shared_graph_s+=total+g['verification_s']
                        if dynamic and spacing==config['graph']['seed_spacing_m'] and tb==config['graph']['seed_time_bin_s']:genome=np.array(g['genome']) if 'genome' in g else None;seed_pipeline_s=total
            write_json(folder/'graphs.json',graphs);runs=[]
            for seed in seeds:
                pair=[]
                for seeded in [False,True]:
                    tag=f"{'seeded' if seeded else 'random'}_{seed}.json";print(' NSGA',name,tag,'budget',budget,flush=True)
                    r=jobs.do(name+'/'+tag,lambda:nsga_job(case,env,config,seed,genome,seeded,pop,budget,seed_pipeline_s,jobs.heartbeat));pair.append(r)
                    if r['actual_simulator_calls']!=budget:raise AssertionError('Budget mismatch')
                    actual_calls+=r['actual_simulator_calls']+r['postprocessing_simulator_calls'];checks.append(r['integration_check']['passed'])
                    runs.append(dict(file=tag,seed=seed,seeded=seeded))
                if pair[0]['initial_population_common_sha256']!=pair[1]['initial_population_common_sha256']:raise AssertionError('Population pair mismatch')
            seed_graph=next((g for g in graphs if g['dynamic'] and g['spacing_requested_m']==config['graph']['seed_spacing_m'] and g['time_bin_s']==config['graph']['seed_time_bin_s']),{})
            cs=dict(case=case,graphs_file='graphs.json',runs=runs,graph_preprocessing_and_validation_s=shared_graph_s,graph_diagnostic_simulator_calls=graph_calls,seed_pipeline_s=seed_pipeline_s,seed_available=genome is not None,seed_feasible=seed_graph.get('simulation',{}).get('feasible',False))
            write_json(folder/'case_summary.json',cs);case_results.append(cs)
            write_json(out/'progress.json',dict(completed_cases=len(case_results),total_cases=len(cases),completed_study_simulator_calls=actual_calls))
        technical=bool(tests['passed'] and all(checks) and len(cases)>=val['pilot_cases'] and sum(c['seed_feasible'] for c in case_results)>=val['required_seed_feasible_cases'])
        summary=dict(mode=mode,complete=True,cases=[c['case_id'] for c in cases],actual_simulator_calls=actual_calls,environment_load_s_this_session=env_s,session_wall_s=time.perf_counter()-started,convergence_checks=len(checks),convergence_all_pass=all(checks),seed_feasible_cases=sum(c['seed_feasible'] for c in case_results),technical_pass=technical,publication_ready=False,resumed=resume,limitations=['Reference model, no vessel-specific calibration','Direct heading slew and quasi-steady fuel; no maneuvering hydrodynamics','Approximate arrival-bin pruning in h=0 search','No independent land mask: conservative complete CMEMS corridor','Distinct vessels can share weather: departure-day cluster sensitivity reported','Interrupted jobs restart; completed-study counts exclude interrupted work, recorded separately'])
        summary['complete']=False
        write_json(out/'summary.json',summary)
        if mode=='full' and config['scaling']['enabled']:
            from .scaling import benchmark
            benchmark(config,manifest,env,out,jobs)
        from .report import report
        report(out)
        summary['session_wall_s']=time.perf_counter()-started;summary['complete']=True;write_json(out/'summary.json',summary)
        if mode=='pilot':write_json(gate_path,dict(technical_pass=technical,**sig,pilot_directory=str(out.resolve()),summary=summary))
        if (out/'failure.json').exists():
            old=read_json(out/'failure.json');write_json(out/'previous_failure.json',old);(out/'failure.json').unlink()
        print('FINISHED',out,'technical_pass=',technical,flush=True)
        return out
    except BaseException as exc:
        write_json(out/'failure.json',dict(error=repr(exc),completed_study_calls_so_far=actual_calls,completed_cases=len(case_results),note='Use the same command with --resume; incomplete job will be recomputed.'))
        if (out/'summary.json').exists():
            s=read_json(out/'summary.json');s['complete']=False;write_json(out/'summary.json',s)
        raise

def auto(config,prepared):
    """One-click pilot gate, then full; resume latest matching unfinished run."""
    sig=signature(config,prepared);runs=prepared.parent/'runs'
    def find(mode):
        if not runs.exists():return None
        for p in sorted(runs.glob(mode+'_*'),reverse=True):
            if not (p/'provenance.json').exists():continue
            prov=read_json(p/'provenance.json')
            if any(prov.get(k)!=v for k,v in sig.items()):continue
            status=read_json(p/'summary.json') if (p/'summary.json').exists() else {}
            if not status.get('complete') or (p/'active_job.json').exists():return p
        return None
    gate=read_json(prepared/'pilot_gate.json') if (prepared/'pilot_gate.json').exists() else {}
    if not gate.get('technical_pass') or any(gate.get(k)!=v for k,v in sig.items()):
        p=find('pilot');execute(config,prepared,'pilot',p,resume=p is not None)
    p=find('full');execute(config,prepared,'full',p,resume=p is not None)
