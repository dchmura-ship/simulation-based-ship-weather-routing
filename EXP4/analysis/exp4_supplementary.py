"""Read-only postprocessing of saved Exp4 results. Never imports/runs the simulator."""
import os
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
import sys,json,csv,gzip,zlib,hashlib,time,sqlite3,math,itertools,shutil,platform,ctypes,winreg
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
from scipy.spatial import cKDTree
from scipy import stats
ROOT=Path(__file__).resolve().parents[1]/'src'
OUT=ROOT.parent/'results_summary/supplementary'
WORK=ROOT.parent/'work/supplementary'
sys.path.insert(0,str(ROOT))
class NoSimulationImports:
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'simulator','algorithms','graph_seed','prepare_ais','environment'}:
            raise ImportError('Supplementary postprocessing forbids optimizer and simulator imports: '+fullname)
sys.meta_path.insert(0,NoSimulationImports())
from experiment import task_plan,identity
from result_codec import unpack_array
C=json.loads((ROOT/'config.json').read_text());MAN=json.loads((ROOT/'data/manifest.json').read_text());RH=identity(C,MAN)
BASE=ROOT/'results'/RH[:12]/'full_w6'
METRICS=['fuel_proxy_s','exposure_s','energy_proxy_s','co2_proxy','arrival_time_s','wave_exposure_s','current_exposure_s','distance_m']

def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def ident(x):return hashlib.sha256(canonical(x).encode()).hexdigest()[:20]
def dump(path,x):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(x,indent=2,allow_nan=False),encoding='utf8')
def clean(v):
    if isinstance(v,(float,np.floating)):return float(v) if np.isfinite(v) else ''
    if isinstance(v,np.integer):return int(v)
    return v
class Tables:
    def __init__(self):self.files={};self.counts=Counter()
    def row(self,path,row):
        path=OUT/path
        if path not in self.files:
            path.parent.mkdir(parents=True,exist_ok=True);f=path.open('w',newline='',encoding='utf8');w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();self.files[path]=(f,w)
        self.files[path][1].writerow({k:clean(v) for k,v in row.items()});self.counts[path.relative_to(OUT).as_posix()]+=1
    def close(self):
        for f,w in self.files.values():f.close()
        return dict(self.counts)
def nd(a):
    a=np.asarray(a,float).reshape(-1,2)
    if not len(a):return a
    a=np.unique(a,axis=0);best=np.minimum.accumulate(a[:,1]);keep=np.r_[True,a[1:,1]<best[:-1]]
    return a[keep]
def summary(a):
    a=np.asarray(a,float);a=a[np.isfinite(a)]
    return {'n':len(a),'mean':float(a.mean()) if len(a) else None,'sd':float(a.std(ddof=1)) if len(a)>1 else None,'min':float(a.min()) if len(a) else None,'median':float(np.median(a)) if len(a) else None,'p95':float(np.quantile(a,.95)) if len(a) else None,'max':float(a.max()) if len(a) else None}
def keys(t):
    config={k:t[k] for k in ['stage','scenario','D','population','budget','extra']};cid=ident(config)
    phys=dict(C['simulation']);phys.update({k:v for k,v in t['extra'].items() if k in phys});pid=ident(phys)
    rk={'stage':t['stage'],'case_id':t['case']['case_id'],'scenario':t['scenario'],'physical_model_id':pid}
    return cid,config,pid,phys,ident(rk),rk

def extract(limit=None):
    OUT.mkdir(parents=True,exist_ok=True);WORK.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(WORK/'history.sqlite');db.execute('PRAGMA journal_mode=WAL');db.execute('CREATE TABLE IF NOT EXISTS histories(task_id TEXT PRIMARY KEY, stage TEXT, ref_id TEXT, body BLOB)')
    if db.execute('SELECT COUNT(*) FROM histories').fetchone()[0]:raise RuntimeError('Existing extraction cache: do not overwrite a completed or partial extraction')
    tables=Tables();refs={};configs={};physical={};planned={t['task_id']:t for t in task_plan(C,MAN,'full')};seen=set();start=time.time();counts=Counter()
    files=sorted(BASE.glob('*.json.gz'))
    if SHARD is not None:files=files[SHARD::4]
    for i,p in enumerate(files,1):
        raw=p.read_bytes();r=json.loads(gzip.decompress(raw));t=r['task'];tid=t['task_id'];b=t['budget']
        assert tid not in seen and t==planned[tid] and r['complete'] and r['run_hash']==RH and r['evaluations']==b
        seen.add(tid);cid,cfg,pid,phys,rid,rkey=keys(t);configs[cid]=cfg;physical[pid]=phys
        meta={'task_id':tid,'configuration_id':cid,'normalization_id':rid,'physical_model_id':pid,'stage':t['stage'],'case_id':t['case']['case_id'],'mmsi':t['case']['mmsi'],'scenario':t['scenario'],'D':t['D'],'method':t['method'],'restart':t['restart'],'seed':t['seed'],'population':t['population'],'budget':b,'extra_json':canonical(t['extra'])}
        G=unpack_array(r['G']).ravel();F=unpack_array(r['F']);data=r['metrics'];M=unpack_array(data['numeric']);col={k:j for j,k in enumerate(data['columns'])};ok=G<=0;ix=np.array(r['front_indices'],dtype=int);front=F[ix]
        assert F.shape==(b,2) and len(G)==b and len(M)==b and np.isfinite(F).all() and np.isfinite(G).all()
        assert np.array_equal(ok,data['feasible']) and np.array_equal(front,np.asarray(r['front']).reshape(-1,2)) and ok[ix].all()
        assert np.array_equal(nd(F[ok]),nd(front))
        counts['evaluations']+=b;counts['feasible_candidates']+=int(ok.sum());counts['front_points']+=len(ix);counts['checkpoints']+=len(r['history'])
        timing={k:r[k] for k in ['total_seconds','worker_total_seconds','simulator_seconds','model_seconds','callback_seconds','indicator_seconds','final_evaluation_seconds','peak_process_ram_mb']}
        row=meta|{'evaluations':b,'feasible_candidates':int(ok.sum()),'infeasible_candidates':int((~ok).sum()),'feasible_run':int(bool(len(ix))),'pareto_size':len(ix),'candidate_feasibility':float(ok.mean())}|timing|{'graph_seconds':r['graph']['seconds'],'graph_simulator_evaluations':r['graph']['simulator_evals'],'graph_environment_samples':r['graph'].get('environment_samples'),'graph_status':r['graph']['status']}
        tables.row(Path(t['stage'])/'run_metadata.csv',row)
        tables.row(Path('provenance/source_files.csv'),{'task_id':tid,'relative_source':p.name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'run_hash':r['run_hash']})
        for j in ix:
            tables.row(Path(t['stage'])/'feasible_pareto_metrics.csv',{'task_id':tid,'configuration_id':cid,'normalization_id':rid,'candidate_index':int(j),'constraint_G':float(G[j])}|{k:float(M[j,col[k]]) for k in METRICS})
        for metric in METRICS:
            for subset,indices in [('all_feasible_candidates',ok),('final_pareto',ix)]:
                s=summary(M[indices,col[metric]])
                tables.row(Path(t['stage'])/'feasible_metric_run_statistics.csv',{'task_id':tid,'configuration_id':cid,'method':t['method'],'case_id':t['case']['case_id'],'mmsi':t['case']['mmsi'],'subset':subset,'metric':metric,'total_candidates':b,'n_feasible_candidates':int(ok.sum())}|s)
        reasons=np.asarray(data['reason']);actual=Counter(data['reason']);assert dict(actual)==r['reasons']
        for reason,n in sorted(actual.items()):
            mask=reasons==reason;gs=summary(G[mask]);dist=summary(M[mask,col['distance_m']]);excess=summary(np.maximum(M[mask,col['distance_m']]-C['simulation']['arrival_radius_m'],0))
            tables.row(Path(t['stage'])/'constraint_reasons.csv',{'task_id':tid,'configuration_id':cid,'method':t['method'],'case_id':t['case']['case_id'],'reason':reason,'n_candidates':n,'fraction_of_run':n/b,'n_G_positive':int((G[mask]>0).sum())}|{'G_'+k:v for k,v in gs.items() if k!='n'}|{'distance_m_'+k:v for k,v in dist.items() if k!='n'}|{'goal_excess_m_'+k:v for k,v in excess.items() if k!='n'})
        best=int(np.argmin(G));tables.row(Path(t['stage'])/'best_constraint_candidate.csv',meta|{'candidate_index':best,'constraint_G':float(G[best]),'reason':str(reasons[best]),'feasible':int(ok[best])}|{k:float(M[best,col[k]]) for k in METRICS})
        if rid not in refs:refs[rid]={'key':rkey,'lo':np.array([np.inf,np.inf]),'hi':np.array([-np.inf,-np.inf]),'front':np.empty((0,2)),'runs':0,'feasible_runs':0,'configuration_ids':set()}
        ref=refs[rid];ref['runs']+=1;ref['feasible_runs']+=bool(len(ix));ref['configuration_ids'].add(cid)
        if len(front):ref['front']=nd(np.vstack([ref['front'],front]))
        for h in r['history']:
            hf=np.asarray(h['front']).reshape(-1,2)
            if len(hf):ref['lo']=np.minimum(ref['lo'],hf.min(0));ref['hi']=np.maximum(ref['hi'],hf.max(0))
        assert r['history'][-1]['evaluations']==b
        compact={'meta':meta,'history':r['history'],'front_metrics':[{k:float(M[j,col[k]]) for k in METRICS} for j in ix],'front_indices':ix.tolist()}
        db.execute('INSERT INTO histories VALUES(?,?,?,?)',(tid,t['stage'],rid,zlib.compress(json.dumps(compact,separators=(',',':')).encode(),1)))
        for tel in r['telemetry']:
            gen={'task_id':tid,'configuration_id':cid,'method':t['method'],'evaluations':tel['evals'],'D':tel['D'],'elite_count':tel['elite_count'],'elite_ratio_to_D':tel['elite_ratio_to_D'],'cluster_count':len(tel['cluster_sizes']),'underdetermined_clusters':tel['underdetermined_clusters'],'regularization':tel['regularization'],'fallbacks':tel['fallbacks'],'model_update_seconds':tel['seconds']}
            tables.row(Path(t['stage'])/'covariance_generations.csv',gen);counts['model_updates']+=1
            for cluster,(size,rank,condition) in enumerate(zip(tel['cluster_sizes'],tel['rank_upper_bounds'],tel['cholesky_diagonal_ratio_or_variance_ratio'])):
                tables.row(Path(t['stage'])/'covariance_clusters.csv',{'task_id':tid,'configuration_id':cid,'evaluations':tel['evals'],'cluster_index':cluster,'D':tel['D'],'raw_cluster_size':size,'effective_cluster_size':size or tel['elite_count'],'empty_cluster_replaced_by_elite':int(size==0),'unregularized_rank_upper_bound':rank,'regularization':tel['regularization'],'condition_proxy':condition,'condition_proxy_type':'variance_max_min_ratio' if t['method']=='MOEDA_DIAG' else 'cholesky_diagonal_max_min_ratio','cholesky_fallback':int(condition is None)})
        if i%250==0:db.commit();print(f'EXTRACT shard={SHARD} {i}/{len(files)} elapsed={time.time()-start:.1f}s',flush=True)
        if limit and i>=limit:break
    db.commit();db.close()
    if not limit:assert seen=={p.name.removesuffix('.json.gz') for p in files}
    refout={}
    for rid,v in refs.items():
        valid=bool(len(v['front']));refout[rid]=v['key']|{'runs':v['runs'],'feasible_runs':v['feasible_runs'],'configuration_ids':sorted(v['configuration_ids']),'status':'available' if valid else 'no_feasible_reference','lower':v['lo'].tolist() if valid else None,'upper':v['hi'].tolist() if valid else None,'span':np.maximum(v['hi']-v['lo'],1e-9).tolist() if valid else None,'hv_reference':[1.1,1.1],'reference_front':v['front'].tolist()}
        for j,point in enumerate(v['front']):tables.row(Path('reference_fronts.csv'),{'normalization_id':rid,'point_index':j,'fuel_proxy_s':point[0],'exposure_s':point[1]})
    dump(OUT/'normalization_and_references.json',refout);dump(OUT/'configurations.json',configs);dump(OUT/'physical_models.json',physical)
    dump(WORK/'extraction.json',{'run_hash':RH,'files':len(seen),'counts':dict(counts),'csv_rows':tables.close(),'seconds':time.time()-start,'complete':not limit})
    print('EXTRACTION DONE',flush=True)

def indicators(front,ref):
    a=np.asarray(front,float).reshape(-1,2)
    if not len(a):return 0.,None
    if ref['status']!='available':raise ValueError('Nonempty front without reference')
    a=nd((a-np.asarray(ref['lower']))/np.asarray(ref['span']))
    R=ref.get('_normalized')
    if R is None:R=(np.asarray(ref['reference_front'])-ref['lower'])/ref['span'];ref['_normalized']=R
    rx,ry=ref['hv_reference']; heights=np.r_[ry,a[:-1,1]]-a[:,1];hv=float(np.sum((rx-a[:,0])*heights))
    # Exact 2-D positive-part distance: quadrant boundary candidates plus nearest
    # Euclidean neighbor. For points dominated by A the distance is exactly zero.
    left=np.searchsorted(a[:,0],R[:,0],side='right')-1
    right=np.searchsorted(-a[:,1],-R[:,1],side='left')
    distance=cKDTree(a).query(R,k=1)[0]
    has=left>=0;distance[has]=np.minimum(distance[has],np.maximum(a[left[has],1]-R[has,1],0))
    has=right<len(a);distance[has]=np.minimum(distance[has],np.maximum(a[right[has],0]-R[has,0],0))
    return hv,float(distance.mean())

def verify_indicators():
    rng=np.random.default_rng(42);maxerror=0.
    for i in range(150):
        A=nd(rng.random((40,2)));R=nd(rng.random((70,2)));ref={'status':'available','lower':[0,0],'span':[1,1],'hv_reference':[1.1,1.1],'reference_front':R.tolist()}
        hv,igd=indicators(A,ref);brute=np.linalg.norm(np.maximum(A[None,:,:]-R[:,None,:],0),axis=2).min(1).mean()
        assert abs(igd-brute)<1e-14;maxerror=max(maxerror,abs(igd-brute))
        # Independently integrate rectangles along sorted unique x coordinates.
        xs=np.r_[A[:,0],1.1];expected=sum((xs[j+1]-xs[j])*(1.1-A[:j+1,1].min()) for j in range(len(A)))
        assert abs(hv-expected)<1e-14
    assert indicators([],{'status':'no_feasible_reference'})==(0.,None)
    dump(WORK/'indicator_validation.json',{'randomized_2d_comparisons':150,'max_igd_absolute_error':maxerror,'empty_front_HV':0,'empty_front_IGD_plus':None})

def merge_extractions():
    tables=Tables();refs={};configs={};physical={};counts=Counter();csv_counts=Counter();files=0;elapsed=[]
    for shard in range(4):
        part=WORK/'shards'/str(shard);state=json.loads((part/'extraction.json').read_text());assert state['complete'] and state['run_hash']==RH
        counts.update(state['counts']);csv_counts.update({k.replace('\\','/'):v for k,v in state['csv_rows'].items()});files+=state['files'];elapsed.append(state['seconds'])
        for rid,v in json.loads((part/'data/normalization_and_references.json').read_text()).items():
            if rid not in refs:refs[rid]=v;continue
            old=refs[rid];old['runs']+=v['runs'];old['feasible_runs']+=v['feasible_runs'];old['configuration_ids']=sorted(set(old['configuration_ids'])|set(v['configuration_ids']))
            if v['status']=='available':
                if old['status']=='available':
                    old['lower']=np.minimum(old['lower'],v['lower']).tolist();old['upper']=np.maximum(old['upper'],v['upper']).tolist();old['reference_front']=nd(old['reference_front']+v['reference_front']).tolist()
                else:
                    for k in ['status','lower','upper','reference_front']:old[k]=v[k]
                old['span']=np.maximum(np.asarray(old['upper'])-old['lower'],1e-9).tolist()
        configs.update(json.loads((part/'data/configurations.json').read_text()));physical.update(json.loads((part/'data/physical_models.json').read_text()))
    assert files==32460 and counts['evaluations']==389520000
    # Concatenate all streamed CSVs without loading them into memory.
    for rel in csv_counts:
        if rel=='reference_fronts.csv':continue
        dest=OUT/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('wb') as output:
            header=None
            for shard in range(4):
                src=WORK/'shards'/str(shard)/'data'/rel
                if not src.exists():continue
                with src.open('rb') as f:
                    first=f.readline()
                    if header is None:output.write(first);header=first
                    else:assert header==first,rel
                    shutil.copyfileobj(f,output,1024*1024)
    for rid,v in refs.items():
        for j,point in enumerate(v['reference_front']):tables.row(Path('reference_fronts.csv'),{'normalization_id':rid,'point_index':j,'fuel_proxy_s':point[0],'exposure_s':point[1]})
    csv_counts.update({k:v-csv_counts[k] for k,v in tables.close().items()})
    dump(OUT/'normalization_and_references.json',refs);dump(OUT/'configurations.json',configs);dump(OUT/'physical_models.json',physical)
    dump(WORK/'merged_extraction.json',{'files':files,'counts':dict(counts),'csv_rows':dict(csv_counts),'shard_seconds':elapsed,'run_hash':RH})
    print('MERGED',files,'reference groups',len(refs),'max reference size',max(len(r['reference_front']) for r in refs.values()),flush=True)

def histories(shard):
    global OUT
    refs=json.loads((OUT/'normalization_and_references.json').read_text());part=WORK/'shards'/str(shard);db=sqlite3.connect(part/'history.sqlite')
    OUT=part/'indicators';tables=Tables();start=time.time();done=0;checkpoints=0
    for tid,stage,rid,body in db.execute('SELECT task_id,stage,ref_id,body FROM histories ORDER BY task_id'):
        r=json.loads(zlib.decompress(body));meta=r['meta'];ref=refs[rid];previous=None;hv=0.;igd=None;previous_hv=-1.;previous_igd=float('inf')
        for h in r['history']:
            if previous!=h['front']:hv,igd=indicators(h['front'],ref);previous=h['front']
            assert hv>=previous_hv-1e-10,(tid,'HV decreased');previous_hv=hv
            if igd is not None:assert igd<=previous_igd+1e-10,(tid,'IGD+ increased');previous_igd=igd
            tables.row(Path(stage)/'convergence.csv',{'task_id':tid,'configuration_id':meta['configuration_id'],'normalization_id':rid,'evaluations':h['evaluations'],'elapsed_optimization_s':h['seconds'],'hypervolume':hv,'igd_plus':igd,'igd_available':int(igd is not None),'pareto_size':len(h['front']),'feasible_candidate_fraction':h['feasible_fraction'],'minimum_goal_distance_m':h['min_distance_m'],'reference_front_points':len(ref['reference_front'])});checkpoints+=1
        front=np.array([[m['fuel_proxy_s'],m['exposure_s']] for m in r['front_metrics']]).reshape(-1,2)
        assert np.array_equal(nd(front),nd(previous)),(tid,'final checkpoint/front mismatch')
        selected={k:None for k in METRICS};best=None;score=None
        if len(front):
            scores=((front-ref['lower'])/ref['span'])@np.array([.5,.5]);j=int(np.argmin(scores));score=float(scores[j]);best=r['front_indices'][j];selected=r['front_metrics'][j]
        row=meta|{'feasible_run':int(bool(len(front))),'pareto_size':len(front),'hypervolume':hv,'igd_plus':igd,'igd_available':int(igd is not None),'reference_front_points':len(ref['reference_front']),'selected_feasible_candidate_index':best,'selected_weighted_score':score}|selected
        tables.row(Path(stage)/'final_metrics.csv',row);done+=1
        if done%250==0:print(f'INDICATORS shard={shard} {done}/8115 checkpoints={checkpoints} elapsed={time.time()-start:.1f}s',flush=True)
    db.close();dump(part/'indicators_done.json',{'runs':done,'checkpoints':checkpoints,'csv_rows':tables.close(),'seconds':time.time()-start});print('INDICATORS DONE',shard,flush=True)

def merge_indicators():
    counts=Counter()
    for shard in range(4):counts.update(json.loads((WORK/'shards'/str(shard)/'indicators_done.json').read_text())['csv_rows'])
    for rel in counts:
        with (OUT/rel).open('wb') as output:
            header=None
            for shard in range(4):
                src=WORK/'shards'/str(shard)/'indicators'/rel
                if not src.exists():continue
                with src.open('rb') as f:
                    first=f.readline()
                    if header is None:output.write(first);header=first
                    else:assert header==first
                    shutil.copyfileobj(f,output,1024*1024)
    dump(WORK/'merged_indicators.json',dict(counts));print('Indicator tables merged',flush=True)

def hardware_and_provenance():
    import datetime,importlib.metadata
    observed={'observed_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'historical_campaign_snapshot':False,'logical_processors_visible_now':os.cpu_count(),'platform_now':platform.platform()}
    for path,fields in [(r'HARDWARE\DESCRIPTION\System\CentralProcessor\0',['ProcessorNameString','VendorIdentifier','~MHz']),(r'HARDWARE\DESCRIPTION\System\BIOS',['SystemManufacturer','SystemProductName','BaseBoardManufacturer','BaseBoardProduct'])]:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,path) as key:
                for field in fields:
                    try:observed[field]=winreg.QueryValueEx(key,field)[0]
                    except OSError:observed[field]=None
        except OSError as e:observed[path]={'unavailable':str(e)}
    class Memory(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(s,ctypes.c_ulonglong) for s in ['total_physical','available_physical','total_pagefile','available_pagefile','total_virtual','available_virtual','available_extended_virtual']]
    mem=Memory();mem.length=ctypes.sizeof(mem)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):observed['physical_memory_bytes_now']=mem.total_physical
    size=ctypes.c_ulong(0);ctypes.windll.kernel32.GetLogicalProcessorInformationEx(0,None,ctypes.byref(size))
    buffer=ctypes.create_string_buffer(size.value)
    if ctypes.windll.kernel32.GetLogicalProcessorInformationEx(0,buffer,ctypes.byref(size)):
        import struct
        offset=0;cores=0
        while offset<size.value:
            relationship,length=struct.unpack_from('II',buffer.raw,offset)
            if not length:break
            cores+=relationship==0;offset+=length
        observed['physical_processor_cores_now']=cores
    observed['historical_limitation']='CPU model, physical core count, clock frequency, power mode, background load and RAM configuration were not recorded at campaign start. Current registry/memory observations are not proof of the historical hardware state. CIM access was unavailable.'
    dump(OUT/'provenance/hardware_observed_now.json',observed)
    versions={name:importlib.metadata.version(name) for name in ['numpy','scipy','pandas','pymoo','pyproj','netCDF4','matplotlib','xarray']}
    dump(OUT/'provenance/library_versions.json',{'saved_runtime_versions':json.loads((ROOT/'audit/runtime_versions.json').read_text()),'current_postprocessing_versions':versions,'postprocessing_python':sys.version,'postprocessing_executable':sys.executable,'recorded_environment_freeze':(ROOT/'audit/environment_freeze.txt').read_text().splitlines(),'identity_matches_saved_results':True,'identity_caveat':'The identity function includes Python and six package versions but not hardware or every installed library.'})
    dump(OUT/'provenance/configuration.json',C);dump(OUT/'provenance/frozen_cases.json',MAN)
    sources=['algorithms.py','simulator.py','experiment.py','result_codec.py','environment.py','config.json','data/manifest.json','audit/runtime_versions.json','audit/environment_freeze.txt']
    dump(OUT/'provenance/source_code_and_metadata_hashes.json',{s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in sources})
    invocations=[]
    for p in sorted(BASE.glob('invocation_*.json')):
        inv=json.loads(p.read_text());invocations.append(inv);dump(OUT/'provenance'/p.name,inv)
    actual={'invocations':len(invocations),'measured_campaign_wall_seconds':sum(i['wall_seconds'] for i in invocations),'completed_runs':sum(i['completed_this_invocation'] for i in invocations),'workers':[i['workers'] for i in invocations],'run_hash':RH,'measurement_scope':'Timed execute() interval after source/resume validation and plan preparation: includes process-pool startup, scheduling, completed-task serialization and pool shutdown. Excludes initial validation, data preparation, pilots, subsequent report generation and supplementary postprocessing.','exact_end_to_end_launcher_wall_time':None,'exact_cpu_core_seconds':None,'electricity_or_energy_consumption':None,'historical_hardware_snapshot':None,'thread_limits_in_source':{k:1 for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS']}}
    actual['measured_campaign_wall_hours']=actual['measured_campaign_wall_seconds']/3600;dump(OUT/'campaign_cost.json',actual)
    print('Provenance and hardware metadata saved',flush=True)

def read_csv(path):
    with path.open(encoding='utf8',newline='') as f:yield from csv.DictReader(f)
def number(x):
    try:return float(x) if x not in ['',None] else None
    except (ValueError,TypeError):return None

def analyze():
    started=time.time();tables=Tables();configs=json.loads((OUT/'configurations.json').read_text());rows=[];meta={}
    for stage in sorted({v['stage'] for v in configs.values()}):
        for r in read_csv(OUT/stage/'run_metadata.csv'):meta[r['task_id']]=r
        for r in read_csv(OUT/stage/'final_metrics.csv'):
            r.update({k:v for k,v in meta[r['task_id']].items() if k not in r})
            for k in ['hypervolume','igd_plus','feasible_run','candidate_feasibility','worker_total_seconds','total_seconds','simulator_seconds','model_seconds','callback_seconds','graph_seconds','peak_process_ram_mb']+METRICS:r[k]=number(r.get(k))
            rows.append(r)
    assert len(rows)==32460
    byconfig=defaultdict(list);bycase=defaultdict(list)
    for r in rows:byconfig[r['configuration_id'],r['method']].append(r);bycase[r['configuration_id'],r['method'],r['normalization_id']].append(r)
    for (cid,method),rs in sorted(byconfig.items()):
        cfg=configs[cid];base={'configuration_id':cid}|{k:cfg[k] for k in ['stage','scenario','D','population','budget']}|{'extra_json':canonical(cfg['extra']),'method':method,'n_total_runs':len(rs),'n_feasible_runs':int(sum(r['feasible_run'] for r in rs)),'n_total_cases':len({r['case_id'] for r in rs}),'n_total_vessels':len({r['mmsi'] for r in rs})}
        for metric in METRICS:
            available=[r for r in rs if r['feasible_run'] and r[metric] is not None];s=summary([r[metric] for r in available])
            tables.row(Path(cfg['stage'])/'feasible_objective_statistics.csv',base|{'selection':'minimum_equal_weight_normalized_objective_score_on_final_feasible_front','metric':metric,'n_available_cases':len({r['case_id'] for r in available}),'n_available_vessels':len({r['mmsi'] for r in available})}|s)
        tables.row(Path(cfg['stage'])/'runtime_statistics.csv',base|{'sum_worker_seconds':sum(r['worker_total_seconds'] for r in rs),'mean_worker_seconds':np.mean([r['worker_total_seconds'] for r in rs]),'median_worker_seconds':np.median([r['worker_total_seconds'] for r in rs]),'sum_simulator_seconds':sum(r['simulator_seconds'] for r in rs),'sum_model_seconds':sum(r['model_seconds'] for r in rs),'sum_callback_seconds':sum(r['callback_seconds'] for r in rs),'sum_graph_seconds':sum(r['graph_seconds'] for r in rs),'max_recorded_process_peak_ram_mb':max(r['peak_process_ram_mb'] for r in rs),'successful_run_fraction':np.mean([r['feasible_run'] for r in rs])})
    for (cid,method,rid),rs in sorted(bycase.items()):
        for metric in ['hypervolume','igd_plus']:
            av=[r[metric] for r in rs if r[metric] is not None]
            tables.row(Path(configs[cid]['stage'])/'indicator_case_statistics.csv',{'configuration_id':cid,'normalization_id':rid,'method':method,'case_id':rs[0]['case_id'],'mmsi':rs[0]['mmsi'],'metric':metric,'n_total_runs':len(rs),'n_feasible_runs':int(sum(r['feasible_run'] for r in rs))}|summary(av))
    # Run-balanced summaries of feasible candidate and final-front distributions.
    for stage in sorted({v['stage'] for v in configs.values()}):
        collected=defaultdict(list)
        for r in read_csv(OUT/stage/'feasible_metric_run_statistics.csv'):collected[r['configuration_id'],r['method'],r['subset'],r['metric']].append(r)
        for (cid,method,subset,metric),rs in collected.items():
            available=[r for r in rs if int(r['n'])>0]
            tables.row(Path(stage)/'feasible_distribution_statistics.csv',{'configuration_id':cid,'method':method,'subset':subset,'metric':metric,'n_total_runs':len(rs),'n_runs_with_available_values':len(available),'n_candidates_total':sum(int(r['n']) for r in rs),'aggregation':'equal_weight_per_run_mean_not_independent_candidate_inference'}|summary([float(r['mean']) for r in available]))
    # Statistical comparisons use matched cases before vessel aggregation.
    metrics=['hypervolume','igd_plus','feasible_run','candidate_feasibility','worker_total_seconds']+METRICS[:5]
    cfggroups=defaultdict(list)
    for r in rows:cfggroups[r['configuration_id']].append(r)
    for cid,rs in sorted(cfggroups.items()):
        methods=sorted({r['method'] for r in rs});stage=configs[cid]['stage'];vessels=sorted({r['mmsi'] for r in rs})
        for metric in metrics:
            casevalues=defaultdict(list)
            for r in rs:
                if r[metric] is not None:casevalues[r['method'],r['mmsi'],r['case_id']].append(r[metric])
            means={k:float(np.mean(v)) for k,v in casevalues.items()}
            for (method,ship,case),v in means.items():tables.row(Path(stage)/'statistical_case_means.csv',{'configuration_id':cid,'metric':metric,'method':method,'mmsi':ship,'case_id':case,'n_available_restarts':len(casevalues[method,ship,case]),'mean':v})
            family=[]
            for left,right in itertools.combinations(methods,2):
                differences=[];matched_cases=0;run_counts=[]
                for ship in vessels:
                    common=sorted({case for method,s,case in means if method==left and s==ship}&{case for method,s,case in means if method==right and s==ship})
                    if not common:continue
                    av=float(np.mean([means[left,ship,case] for case in common]));bv=float(np.mean([means[right,ship,case] for case in common]));differences.append(av-bv);matched_cases+=len(common)
                    tables.row(Path(stage)/'wilcoxon_vessel_pairs.csv',{'configuration_id':cid,'metric':metric,'method_a':left,'method_b':right,'mmsi':ship,'n_matched_cases':len(common),'matched_case_ids_json':canonical(common),'value_a':av,'value_b':bv,'difference_a_minus_b':av-bv})
                d=np.asarray(differences);nz=d[d!=0];rank=stats.rankdata(abs(nz));effect=float(np.sum(rank*np.sign(nz))/rank.sum()) if len(nz) else (0. if len(d) else None)
                p=stat=None;status='no_paired_vessels'
                if len(d):
                    if len(nz):result=stats.wilcoxon(d,zero_method='wilcox',method=stats.PermutationMethod(n_resamples=np.inf));p=float(result.pvalue);stat=float(result.statistic);status='available_small_n_exact_sign_permutation'
                    else:p=1.;stat=0.;status='all_zero_differences'
                family.append({'configuration_id':cid,'metric':metric,'method_a':left,'method_b':right,'n_total_vessels':len(vessels),'n_paired_vessels':len(d),'n_missing_vessels':len(vessels)-len(d),'n_matched_cases':matched_cases,'n_nonzero_pairs':len(nz),'n_zero_pairs':len(d)-len(nz),'wilcoxon_statistic':stat,'p_value':p,'rank_biserial_a_minus_b':effect,'mean_difference_a_minus_b':float(d.mean()) if len(d) else None,'status':status})
            valid=sorted([r for r in family if r['p_value'] is not None],key=lambda r:r['p_value']);maximum=0.
            for rank,row in enumerate(valid):maximum=max(maximum,min(1,row['p_value']*(len(valid)-rank)));row['p_holm']=maximum
            for row in family:row.setdefault('p_holm',None);row['holm_family_size_tested']=len(valid);row['holm_family_size_planned']=len(family);tables.row(Path(stage)/'wilcoxon_holm_rank_biserial.csv',row)
            complete=[];n_cases=0
            if len(methods)>=3:
                for ship in vessels:
                    sets=[{case for method,s,case in means if method==m and s==ship} for m in methods];common=sorted(set.intersection(*sets))
                    if common:
                        values=[float(np.mean([means[m,ship,case] for case in common])) for m in methods];complete.append(values);n_cases+=len(common)
                        for method,value in zip(methods,values):tables.row(Path(stage)/'friedman_vessel_blocks.csv',{'configuration_id':cid,'metric':metric,'mmsi':ship,'method':method,'n_matched_cases':len(common),'matched_case_ids_json':canonical(common),'value':value})
            statistic=pvalue=None;status='fewer_than_three_methods' if len(methods)<3 else 'fewer_than_three_complete_vessels'
            if len(complete)>=3:
                array=np.asarray(complete)
                if np.all(np.ptp(array,axis=1)==0):statistic=0.;pvalue=1.;status='all_methods_tied_within_every_block'
                else:
                    result=stats.friedmanchisquare(*array.T);statistic=float(result.statistic);pvalue=float(result.pvalue);status='asymptotic_small_sample_caution'
            tables.row(Path(stage)/'friedman_tests.csv',{'configuration_id':cid,'metric':metric,'methods_json':canonical(methods),'n_methods':len(methods),'n_total_vessels':len(vessels),'n_complete_vessels':len(complete),'n_matched_cases':n_cases,'statistic':statistic,'p_value':pvalue,'status':status})
    # Cases with no success among all methods represented in a configuration.
    allcases=defaultdict(list)
    for r in rows:allcases[r['configuration_id'],r['case_id']].append(r)
    zero={k:rs for k,rs in allcases.items() if not any(r['feasible_run'] for r in rs)};caseinfo={r['case_id']:r for r in MAN['cases']};best={};mindistance={}
    for stage in sorted({v['stage'] for v in configs.values()}):
        for r in read_csv(OUT/stage/'best_constraint_candidate.csv'):best[r['task_id']]=r
        for r in read_csv(OUT/stage/'constraint_reasons.csv'):
            key=r['configuration_id'],r['case_id'];mindistance[key]=min(mindistance.get(key,float('inf')),float(r['distance_m_min']))
    for (cid,case),rs in sorted(zero.items()):
        methods=sorted({r['method'] for r in rs});info=caseinfo[case];cfg=configs[cid]
        tables.row(Path('all_methods_failed_cases.csv'),{'configuration_id':cid,'stage':cfg['stage'],'scenario':cfg['scenario'],'D':cfg['D'],'population':cfg['population'],'budget':cfg['budget'],'extra_json':canonical(cfg['extra']),'case_id':case,'mmsi':info['mmsi'],'n_methods':len(methods),'multi_method_comparison':int(len(methods)>1),'methods_json':canonical(methods),'n_runs':len(rs),'n_evaluations':sum(int(r['budget']) for r in rs),'minimum_recorded_G':min(float(best[r['task_id']]['constraint_G']) for r in rs),'minimum_recorded_endpoint_distance_m':mindistance[cid,case],'straight_line_distance_m':info['distance_m'],'arrival_radius_m':C['simulation']['arrival_radius_m'],'horizon_s':info['horizon_s'],'minimum_straight_line_mean_ground_speed_ms':max(0,info['distance_m']-C['simulation']['arrival_radius_m'])/info['horizon_s'],'initial_AIS_ground_speed_ms':info['sog_ms'],'mean_wave_m':info['mean_wave_m'],'mean_current_ms':info['mean_current_ms'],'interpretation':'empirical_failure_not_proof_of_unreachability'})
        for method in methods:
            subset=[r for r in rs if r['method']==method];winner=min(subset,key=lambda r:float(best[r['task_id']]['constraint_G']));candidate=best[winner['task_id']]
            tables.row(Path('all_methods_failed_best_candidates.csv'),{'configuration_id':cid,'case_id':case,'method':method,'n_runs':len(subset),'task_id':winner['task_id'],'candidate_index':candidate['candidate_index'],'minimum_G':candidate['constraint_G'],'reason':candidate['reason'],'distance_m':candidate['distance_m'],'goal_excess_m':max(0,float(candidate['distance_m'])-C['simulation']['arrival_radius_m']),'fuel_proxy_s_infeasible_diagnostic_only':candidate['fuel_proxy_s'],'exposure_s_infeasible_diagnostic_only':candidate['exposure_s'],'arrival_time_s':None})
        witnesses=defaultdict(list)
        for other in rows:
            if other['case_id']==case and other['scenario']==cfg['scenario'] and other['physical_model_id']==rs[0]['physical_model_id'] and other['configuration_id']!=cid and other['feasible_run']:
                witnesses[other['configuration_id'],other['method']].append(other)
        for (othercid,method),w in witnesses.items():tables.row(Path('all_methods_failed_cross_configuration_evidence.csv'),{'failed_configuration_id':cid,'case_id':case,'successful_configuration_id':othercid,'method':method,'stage':configs[othercid]['stage'],'D':configs[othercid]['D'],'population':configs[othercid]['population'],'budget':configs[othercid]['budget'],'extra_json':canonical(configs[othercid]['extra']),'n_successful_runs':len(w),'example_task_id':w[0]['task_id'],'interpretation':'same_case_scenario_and_physical_model_but_different_control_or_search_configuration_not_a_pooled_comparison'})
    # Aggregate reason counts and covariance telemetry separately for every configuration.
    covtot=Counter();reasontot=Counter()
    for stage in sorted({v['stage'] for v in configs.values()}):
        rg={}
        for r in read_csv(OUT/stage/'constraint_reasons.csv'):
            key=(r['configuration_id'],r['method'],r['reason']);reasontot[r['reason']]+=int(r['n_candidates'])
            if key not in rg:rg[key]={'n_runs_with_reason':0,'n_candidates':0,'min_G':float('inf'),'max_G':0.,'sum_G':0.}
            x=rg[key];x['n_runs_with_reason']+=1;x['n_candidates']+=int(r['n_candidates']);x['min_G']=min(x['min_G'],float(r['G_min']));x['max_G']=max(x['max_G'],float(r['G_max']));x['sum_G']+=float(r['G_mean'])*int(r['n_candidates'])
            if (r['configuration_id'],r['case_id']) in zero:tables.row(Path('all_methods_failed_reason_counts.csv'),r)
        for (cid,method,reason),v in rg.items():tables.row(Path(stage)/'constraint_reason_summary.csv',{'configuration_id':cid,'method':method,'reason':reason,'n_total_runs':len(byconfig[cid,method]),'n_runs_with_reason':v['n_runs_with_reason'],'n_candidates':v['n_candidates'],'min_G':v['min_G'],'max_G':v['max_G'],'mean_G':v['sum_G']/v['n_candidates']})
        if not (OUT/stage/'covariance_generations.csv').exists():continue
        cg={}
        for r in read_csv(OUT/stage/'covariance_generations.csv'):
            key=(r['configuration_id'],r['method'])
            if key not in cg:cg[key]={'runs':set(),'n_updates':0,'n_clusters':0,'n_underdetermined_clusters':0,'fallbacks':0,'model_update_seconds_sum':0.,'regularization_min':float('inf'),'regularization_max':0.}
            x=cg[key];x['runs'].add(r['task_id']);x['n_updates']+=1;x['n_clusters']+=int(r['cluster_count']);x['n_underdetermined_clusters']+=int(r['underdetermined_clusters']);x['fallbacks']+=int(r['fallbacks']);x['model_update_seconds_sum']+=float(r['model_update_seconds']);x['regularization_min']=min(x['regularization_min'],float(r['regularization']));x['regularization_max']=max(x['regularization_max'],float(r['regularization']))
        for (cid,method),v in cg.items():
            n=len(v.pop('runs'));tables.row(Path(stage)/'covariance_summary.csv',{'configuration_id':cid,'method':method,'n_runs':n}|v|{'fallback_fraction':v['fallbacks']/v['n_clusters'],'underdetermined_fraction':v['n_underdetermined_clusters']/v['n_clusters']});covtot['updates']+=v['n_updates'];covtot['clusters']+=v['n_clusters'];covtot['fallbacks']+=v['fallbacks']
        print('ANALYSIS stage',stage,'complete',flush=True)
    cost=json.loads((OUT/'campaign_cost.json').read_text());cost.update(sum_recorded_worker_seconds=sum(r['worker_total_seconds'] for r in rows),sum_recorded_simulator_seconds=sum(r['simulator_seconds'] for r in rows),sum_recorded_model_seconds=sum(r['model_seconds'] for r in rows),sum_recorded_callback_seconds=sum(r['callback_seconds'] for r in rows),sum_recorded_graph_seconds=sum(r['graph_seconds'] for r in rows),max_recorded_process_peak_ram_mb=max(r['peak_process_ram_mb'] for r in rows),worker_timer_scope='Simulator construction plus run(); excludes result serialization. Wall timer includes serialization. Component timers are not additive to campaign wall time because workers overlap and model timing may overlap framework overhead.',peak_ram_scope='Per-process lifetime peak working set sampled per task. Workers are reused; peaks are not isolated per-task memory and must not be summed as simultaneous campaign RAM.')
    dump(OUT/'campaign_cost.json',cost)
    dump(WORK/'analysis.json',{'csv_rows':tables.close(),'zero_success_configuration_cases':len(zero),'covariance':dict(covtot),'reasons':dict(reasontot),'seconds':time.time()-started})
    print('ANALYSIS DONE',flush=True)

def convergence_summaries_and_validation():
    tables=Tables();configs=json.loads((OUT/'configurations.json').read_text());old={r['task_id']:r for r in read_csv(ROOT/'audit_full/runs_checked.csv')};maxhv=0.;nfinal=0;ncheck=0;counts=Counter()
    for stage in sorted({v['stage'] for v in configs.values()}):
        final={r['task_id']:r for r in read_csv(OUT/stage/'final_metrics.csv')};nfinal+=len(final);acc={};previous=None;last=None
        for tid,r in final.items():
            assert tid in old and int(r['budget'])==int(old[tid]['budget']);error=abs(float(r['hypervolume'])-float(old[tid]['hypervolume']));maxhv=max(maxhv,error);assert error<1e-9
            assert (r['igd_plus']=='')==(r['feasible_run']=='0');assert float(r['hypervolume'])>=0
            if r['igd_plus']!='':assert float(r['igd_plus'])>=0
        def finish(last):
            if last is None:return
            f=final[last['task_id']];assert int(last['evaluations'])==int(f['budget']);assert last['hypervolume']==f['hypervolume'] and last['igd_plus']==f['igd_plus']
        for r in read_csv(OUT/stage/'convergence.csv'):
            if r['task_id']!=previous:finish(last);previous=r['task_id'];last=None
            if last is not None:assert int(r['evaluations'])>int(last['evaluations'])
            last=r;ncheck+=1;f=final[r['task_id']];key=(r['configuration_id'],f['method'],r['normalization_id'],int(r['evaluations']))
            if key not in acc:acc[key]={'n':0,'nh':0,'h':0.,'hh':0.,'ni':0,'i':0.,'ii':0.}
            x=acc[key];x['n']+=1;hv=float(r['hypervolume']);x['nh']+=1;x['h']+=hv;x['hh']+=hv*hv
            if r['igd_plus']!='':igd=float(r['igd_plus']);x['ni']+=1;x['i']+=igd;x['ii']+=igd*igd
            else:assert int(r['pareto_size'])==0 and hv==0
        finish(last)
        for (cid,method,rid,ev),x in sorted(acc.items()):
            nh=x['nh'];ni=x['ni'];tables.row(Path(stage)/'convergence_case_statistics.csv',{'configuration_id':cid,'method':method,'normalization_id':rid,'evaluations':ev,'n_runs_at_checkpoint':x['n'],'n_available_hv':nh,'mean_hv':x['h']/nh,'sd_hv':math.sqrt(max(0,(x['hh']-x['h']**2/nh)/(nh-1))) if nh>1 else None,'n_available_igd_plus':ni,'mean_igd_plus':x['i']/ni if ni else None,'sd_igd_plus':math.sqrt(max(0,(x['ii']-x['i']**2/ni)/(ni-1))) if ni>1 else None})
        # Additional multiplicity adjustment for the exploratory Friedman family.
        fried=list(read_csv(OUT/stage/'friedman_tests.csv'));groups=defaultdict(list)
        for r in fried:groups[r['configuration_id']].append(r)
        for cid,rs in groups.items():
            good=sorted([r for r in rs if r['p_value']!=''],key=lambda r:float(r['p_value']));maximum=0
            for rank,row in enumerate(good):maximum=max(maximum,min(1,float(row['p_value'])*(len(good)-rank)));row['p_holm_across_metrics']=maximum
            for row in rs:row.setdefault('p_holm_across_metrics',None);row['family_size_tested']=len(good);tables.row(Path(stage)/'friedman_holm_across_metrics.csv',row)
        print('CONVERGENCE VALIDATED',stage,flush=True)
    assert nfinal==32460
    extracted=json.loads((WORK/'merged_extraction.json').read_text());assert ncheck==extracted['counts']['checkpoints']
    dump(WORK/'convergence_validation.json',{'final_runs_checked':nfinal,'checkpoints_checked':ncheck,'maximum_final_HV_difference_from_previous_audit':maxhv,'empty_front_semantics':'HV=0; IGD+ undefined','csv_rows':tables.close()})

def final_documentation():
    state=json.loads((WORK/'merged_extraction.json').read_text());analysis=json.loads((WORK/'analysis.json').read_text());valid=json.loads((WORK/'convergence_validation.json').read_text());cost=json.loads((OUT/'campaign_cost.json').read_text());refs=json.loads((OUT/'normalization_and_references.json').read_text());configs=json.loads((OUT/'configurations.json').read_text())
    dump(OUT/'validation.json',{'source_run_hash':RH,'files':state['files'],'extracted_counts':state['counts'],'indicator_unit_checks':json.loads((WORK/'indicator_validation.json').read_text()),'convergence_checks':{k:v for k,v in valid.items() if k!='csv_rows'},'new_optimizer_evaluations':0,'new_simulator_evaluations':0,'optimizer_simulator_import_guard_enabled':True,'raw_result_source_policy':'read only'})
    dump(OUT/'statistical_protocol.json',{'unit':'vessel','restart_aggregation':'arithmetic mean of available values within a case','paired_support':'intersect available cases within each vessel before comparing methods','wilcoxon':{'alternative':'two-sided','zero_method':'wilcox','p_value_method':'exhaustive sign permutations','effect':'rank_biserial=(positive_rank_sum-negative_rank_sum)/nonzero_rank_sum','holm_family':'all available method-pair comparisons within the same configuration_id and metric'},'friedman':{'minimum_methods':3,'minimum_complete_vessels':3,'p_value_method':'chi-square approximation; small-sample caution','additional_holm_family':'available metrics within the same configuration_id'},'single_method_sensitivity':'between-method tests are not applicable; no across-parameter tests substituted','missing_IGD_plus':'excluded with available-observation counts; never replaced by zero','objective_metrics':'only selected feasible representatives','cross_physical_model_indicator_tests':False,'note':'This supplementary protocol makes matched-case support and exact sign-permutation inference explicit; it should be cited instead of assuming every p-value uses the earlier summary-report implementation.'})
    coverage={}
    for stage in sorted({v['stage'] for v in configs.values()}):
        for r in read_csv(OUT/stage/'final_metrics.csv'):
            cid=r['configuration_id'];method=r['method']
            if cid not in coverage:coverage[cid]={'configuration':configs[cid],'methods':{}}
            if method not in coverage[cid]['methods']:coverage[cid]['methods'][method]={'runs':0,'feasible_runs':0,'available_final_hv':0,'available_final_igd_plus':0,'available_feasible_objective_representatives':0}
            v=coverage[cid]['methods'][method];v['runs']+=1;v['feasible_runs']+=int(r['feasible_run']);v['available_final_hv']+=r['hypervolume']!='';v['available_final_igd_plus']+=r['igd_plus']!='';v['available_feasible_objective_representatives']+=r['fuel_proxy_s']!=''
    for v in coverage.values():v['between_method_tests_applicability']='single_method_not_applicable' if len(v['methods'])==1 else 'see_per_metric_paired_vessel_counts'
    dump(OUT/'availability_by_configuration.json',coverage)
    mainfail=[r for r in read_csv(OUT/'all_methods_failed_cases.csv') if r['stage']=='main' and r['scenario']=='full']
    lines=['# Exp4 supplementary data','',f'This package contains read-only postprocessing of **{state["files"]:,} completed full_w6 runs** and **{state["counts"]["evaluations"]:,} recorded optimizer evaluations**. The source computation ID is `{RH}`. All content is in English. No optimizer, trajectory simulator, control replay, or AIS/weather preparation was executed.','', '## Coverage and directory structure','', '| Requested analysis | Files |','|---|---|','| Final IGD+ and HV | `<stage>/final_metrics.csv`, `indicator_case_statistics.csv` |','| HV and IGD+ convergence versus evaluations | `<stage>/convergence.csv`, `convergence_case_statistics.csv` |','| Fuel, exposure, energy, CO2, arrival time | `<stage>/feasible_pareto_metrics.csv`, `final_metrics.csv` |','| Feasible-only objective statistics and observation counts | `<stage>/feasible_objective_statistics.csv`, `feasible_metric_run_statistics.csv`, `feasible_distribution_statistics.csv` |','| Infeasibility reasons and constraints | `<stage>/constraint_reasons.csv`, `constraint_reason_summary.csv`, `best_constraint_candidate.csv` |','| MOEDA covariance diagnostics | `<stage>/covariance_generations.csv`, `covariance_clusters.csv`, `covariance_summary.csv` |','| Vessel-level statistical tests | `<stage>/friedman_tests.csv`, `friedman_holm_across_metrics.csv`, `wilcoxon_holm_rank_biserial.csv`, supporting matched-block tables |','| Actual cost, hardware and software | `campaign_cost.json`, `provenance/` |','| All-methods-failed cases | `all_methods_failed_*.csv`, `FAILED_CASES.md` |','', 'Stages are kept in separate directories: main, scaling, ablation, sensitivity_population, sensitivity_elites, sensitivity_budget, sensitivity_nomoto_T_s, and sensitivity_nomoto_K_per_s. Every sensitivity setting has its own configuration_id; no configuration-level statistic pools distinct settings.','', '## Identifiers and joining tables','', '`task_id` uniquely identifies a run. `configuration_id` identifies stage, scenario, dimension, population, evaluation budget and all extra parameters, excluding the method, case and restart. `configurations.json` is the authoritative registry. `normalization_id` identifies stage, case, scenario and physical model. `physical_model_id` refers to `physical_models.json`. Compact tables join to run_metadata.csv or final_metrics.csv by task_id.','', 'CSV files use UTF-8, one header row, decimal points, and empty fields for unavailable numeric values. JSON uses null for unavailable values. Zero is a measured/computed zero. Counts are integers. Files may exceed spreadsheet row limits; use a CSV-capable analysis tool.','', '## Indicator definitions and reference construction','', 'Both objectives are minimized: fuel_proxy_s and exposure_s. Within each normalization_id, the lower and upper bounds are the componentwise minima and maxima of **all feasible fronts at all saved checkpoints**, pooled over the methods and applicable configurations in that group. The span is max(upper-lower, 1e-9) componentwise; normalization is (F-lower)/span. The HV reference is (1.1, 1.1). Bounds and exact empirical reference fronts are frozen in normalization_and_references.json and reference_fronts.csv.','', 'The empirical IGD+ reference is the nondominated union of final feasible fronts in the group. This equals the nondominated union of all checkpoint fronts because each run archives every evaluated feasible nondominated solution and final fronts dominate or retain earlier feasible points. Reference construction uses the final results retrospectively; it is not an independent true Pareto front or an online stopping criterion.','', '`IGD+(A,R) = mean over r in R of min over a in A of sqrt(sum_j max(a_j-r_j,0)^2)`, with both sets normalized using the same group bounds. The exact two-dimensional computation was checked against direct positive-part distances. No reference-front subsampling or approximate nearest-neighbor search is used. **An empty feasible front has HV=0 and undefined IGD+**, including when the entire reference group is empty. All availability counts are explicit.','', 'Native checkpoint evaluations are preserved; no interpolation, extrapolation or invented evaluation-zero values are added. Convergence reflects the cumulative external feasible archive, not just the current generation. Some population settings produce additional within-checkpoint entries, which remain in the data.','', '## Comparability','', '**Do not directly compare HV or IGD+ across different normalization IDs or physical models.** Indicator summary curves are therefore separated by normalization_id. Scaling dimensions within the same case/scenario/stage share bounds. Nonphysical sensitivity settings share reference bounds within their stage and case, but their results remain separate configurations. Nomoto settings alter the physical model and have separate normalization groups. No test in this package compares indicator values across different physical models.','', 'Vessel-level method comparisons pair methods within the same cases and configurations, so each within-case comparison uses identical normalization. Averaging matched case scores is a composite normalized benchmark measure, not a physical HV comparison across cases. Main and scaling D=80 reuse the same seeds and represent duplicated experimental configurations, not independent evidence.','', '## Feasible-only objectives','', 'feasible_pareto_metrics.csv contains every stored final feasible Pareto point and its original candidate index, without simulation or control reconstruction. final_metrics.csv selects one **feasible** representative per successful run by minimizing 0.5*normalized_fuel + 0.5*normalized_exposure; ties use stored front order. Its objective/arrival fields remain empty for unsuccessful runs. The selected candidate is not the independent minimum of every reported metric.','', 'feasible_objective_statistics.csv summarizes these representatives and reports n_total_runs, n_feasible_runs, n (available observations), available cases and vessels. feasible_metric_run_statistics.csv separately describes all feasible evaluated candidates and final-front candidates within each run. feasible_distribution_statistics.csv aggregates those run means with equal run weights and reports the total candidate count. Candidate-level observations are correlated and are never treated as independent inference units.','', 'Fuel and energy are uncalibrated time-integrated proxy quantities (seconds of dimensionless load); CO2 proxy is exactly 3.2 times fuel proxy, not kg of measured emissions. Exposure is a time-integrated normalized environmental proxy in seconds. Arrival time is elapsed simulation time in seconds and is available only for arrival. Distances are metres. Saved duplicate candidate evaluations remain counted in budgets and distribution summaries.','', '## Constraints and failure diagnostics','', 'Feasibility is defined by recorded G<=0 and arrival within the 2,000 m target radius before the 7,200 s horizon. Successful intersection detection forces G=0. Otherwise G is max(endpoint_distance-arrival_radius,0), plus 1,000,000 for invalid environmental termination; every non-arrival is floored at 1e-6. G is a penalized optimization constraint, not a pure physical distance. goal_excess_m separately reports the physical endpoint excess. Reason categories are arrived, horizon_goal_miss, outside_domain, missing_data and land_mask_proxy when present. An unobserved category is not silently assigned a positive count.','', 'Reason summaries cover **all evaluated candidates**, not independent routes or only final populations. Missing environmental data and boundary failures must not be interpreted as safe zero exposure. best_constraint_candidate.csv includes explicitly marked infeasible diagnostics; those values are excluded from feasible objective statistics and tests.','', '## Covariance diagnostics','', 'For each saved model update, the package exports elite count, elite-count-to-dimension ratio, raw cluster sizes, rank upper bounds, underdetermined-cluster counts, regularization and fallback counts. Empty clusters were replaced by the full elite set; both raw and effective sizes are exported. The full-covariance update was C_reg=(1-lambda)*C + lambda*max(trace(C)/D,1e-6)*I + 1e-6*I, with lambda=0.08 in this campaign. A singleton cluster used 0.01*I before regularization. The diagonal variant used the corresponding variance shrinkage.','', 'The stored full-covariance diagnostic is max(diag(L))/min(diag(L)) for the Cholesky factor, **not an exact covariance condition number**. The diagonal variant stores max(variance)/min(variance). Rank values are upper bounds for the unregularized sample covariance, not measured matrix ranks. Cholesky failure triggers the stored Gaussian fallback; the sampler then clips controls to bounds. No full matrices, eigenvalues, exact condition numbers, fallback samples or clipping frequencies were saved, so these cannot be reconstructed without additional algorithm execution.','', '## Statistical protocol','', 'For each configuration and metric, average available restarts within each case. For each method pair, retain cases available for both methods within a vessel, average these matched case means, and use vessels as paired units. Objective tests use only feasible selected representatives; IGD+ tests exclude unavailable runs. Consequently, feasible-only objective comparisons are conditional on success and may have differing numbers of available restarts; inspect statistical_case_means.csv. HV and run success include failures.','', 'Two-sided Wilcoxon signed-rank p-values use exhaustive sign permutations (at most seven vessel pairs), discarding zero differences in rank sums. Rank-biserial correlation is (sum positive ranks - sum negative ranks)/sum nonzero ranks for A-B. Positive values mean A has larger metric values; whether that is preferable depends on the metric. All-zero differences yield p=1 and effect=0; no paired vessels yields unavailable values. Holm correction is applied to available method-pair tests separately within each configuration and metric; planned and tested family sizes are reported.','', 'Friedman tests use cases available for all compared methods within each vessel, with at least three methods and three complete vessels. The chi-square approximation is labeled with a small-sample caution. All-method ties yield statistic=0 and p=1. friedman_holm_across_metrics.csv additionally corrects the available Friedman metrics within each configuration. Single-method sensitivity configurations do not support between-method Friedman or Wilcoxon tests; their unavailable status is explicit. No across-parameter tests are substituted.','', 'The supplied scope does not support strong population-wide claims from seven vessels. Missing observations, zero differences, matched cases and paired vessel values are supplied for every test. No exclusion or method tuning was performed to obtain a preferred ranking.','', '## Actual computational cost','', f'The recorded timed full execution interval is **{cost["measured_campaign_wall_seconds"]:.6f} seconds ({cost["measured_campaign_wall_hours"]:.4f} hours)**, using six worker processes. This includes process-pool work and serialization after scheduling begins, but excludes preparation, pilots, pre-run validation, report generation and this supplementary analysis. Summed task/component times and process-lifetime peak working sets are reported separately and must not be confused with elapsed wall time, CPU core-seconds or simultaneous RAM.','', 'Hardware observed during supplementary analysis is explicitly dated and not presented as a historical campaign-start snapshot. Exact historical core utilization, power profile, CPU time, electricity consumption and launcher end-to-end wall time are unavailable. Library metadata and the saved environment inventory are included.','', '## Reproducibility and unavailable information','', 'provenance/source_files.csv identifies all raw result files by task_id, size and SHA-256. Source/configuration hashes and frozen case metadata are included. The extraction and all calculations used the existing float64 values; no optimizers, simulators or control materialization were invoked. Full raw candidate-by-candidate dumps and control arrays are not duplicated in this ZIP: all final feasible front metrics and sufficient per-run distribution/constraint summaries are provided, with raw-file provenance retained.','', 'Unavailable from saved outputs: true Pareto fronts, full covariance matrices/eigensystems, exact covariance condition numbers, true fuel or CO2 in physical mass units, failed-route arrival times, exact failure positions/times along unrecorded trajectories, historical hardware telemetry, CPU core-seconds and energy use. Failure of every tested algorithm is empirical evidence, not proof of mathematical infeasibility.','', 'See FAILED_CASES.md for case-level interpretation, DATA_DICTIONARY.md for table/column guidance, validation.json for checks, and package_manifest.json for file hashes.']
    lines+=['', '## Additional interpretation notes','', 'Environmental exposure is the sum of the saved wave and current exposure components. ERA5 wind is used for case characterization, not as a separate simulated force or objective term in this implementation. CO2 is an exact scaled copy of fuel proxy, so their tests are not independent lines of evidence.','', 'The recorded underdetermined-cluster count uses the original rule raw_cluster_size <= D. Empty clusters were subsequently replaced by the elite set, so this recorded count is not an exact count of rank-deficient effective covariance matrices. raw_cluster_size, effective_cluster_size and the recorded rank upper bound allow this distinction to be inspected. Covariance diagnostics are not applicable to NSGA-II, seeded NSGA-II or Random.']
    (OUT/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    report=['# Cases with no feasible solution from any compared method','', 'All-methods-failed is evaluated separately for each configuration, case and scenario over all its saved restarts. Single-method sensitivity configurations are marked and are not multi-algorithm evidence. The following table concerns only the main full-weather comparison (D=80); other configurations are in the CSV files.','', '| Case | Vessel | Runs | Minimum G | Minimum recorded endpoint distance (m) | Required straight-line mean ground speed (m/s) | Initial AIS SOG (m/s) |','|---|---|---:|---:|---:|---:|---:|']
    for r in mainfail:report.append(f"| {r['case_id']} | {r['mmsi']} | {r['n_runs']} | {float(r['minimum_recorded_G']):.6g} | {float(r['minimum_recorded_endpoint_distance_m']):.3f} | {float(r['minimum_straight_line_mean_ground_speed_ms']):.3f} | {float(r['initial_AIS_ground_speed_ms']):.3f} |")
    failure_reasons=defaultdict(Counter)
    for row in read_csv(OUT/'all_methods_failed_reason_counts.csv'):failure_reasons[row['configuration_id'],row['case_id']][row['reason']]+=int(row['n_candidates'])
    closest=list(read_csv(OUT/'all_methods_failed_best_candidates.csv'));witness_path=OUT/'all_methods_failed_cross_configuration_evidence.csv';witnesses=list(read_csv(witness_path)) if witness_path.exists() else []
    for row in mainfail:
        cid,case=row['configuration_id'],row['case_id'];reasons=failure_reasons[cid,case];total=sum(reasons.values());relevant=[r for r in closest if r['configuration_id']==cid and r['case_id']==case];witness=[r for r in witnesses if r['failed_configuration_id']==cid and r['case_id']==case]
        report+=['',f'## Case {case}', '',f"All {row['n_runs']} runs across {row['n_methods']} methods failed under the main full-weather configuration. The recorded case has mean wave height {float(row['mean_wave_m']):.3f} m and mean current speed {float(row['mean_current_ms']):.3f} m/s. Its geometric minimum mean ground speed is {float(row['minimum_straight_line_mean_ground_speed_ms']):.3f} m/s versus initial AIS SOG {float(row['initial_AIS_ground_speed_ms']):.3f} m/s. These are geometric/contextual observations, not a reachability proof.", '', 'Recorded candidate termination counts:','']
        for reason,n in sorted(reasons.items()):report.append(f'- {reason}: {n:,} of {total:,} evaluated candidates ({100*n/total:.3f}%).')
        report+=['', '| Method | Lowest recorded G | Endpoint distance (m) | Reason |','|---|---:|---:|---|']
        for r in relevant:report.append(f"| {r['method']} | {float(r['minimum_G']):.6g} | {float(r['distance_m']):.3f} | {r['reason']} |")
        if witness:
            report+=['',f'There are saved feasible runs in {len({r["successful_configuration_id"] for r in witness})} other configurations for the same case, scenario and physical model. Therefore this case is not uniformly unsolved across the tested configurations. These are cross-configuration feasibility witnesses, not pooled performance comparisons.','', '| Successful stage | D | Population | Budget | Method | Successful runs |','|---|---:|---:|---:|---|---:|']
            for r in witness:report.append(f"| {r['stage']} | {r['D']} | {r['population']} | {r['budget']} | {r['method']} | {r['n_successful_runs']} |")
        else:report+=['', 'No saved feasible witness was found in the other tested configurations with the same case, scenario and physical model. This absence does not prove that the target is unreachable.']
    report+=['', '## Interpretation','', 'The required mean speed is (straight-line start-to-goal distance minus arrival radius) divided by the fixed horizon. It is a necessary geometric lower bound on mean ground-speed magnitude, not a simulated reachable-speed estimate. Initial AIS SOG is ground speed, not through-water speed. Comparing these numbers can identify cases requiring acceleration, but cannot prove they are unreachable: currents, heading, wave attenuation, acceleration dynamics and control bounds also matter.','', 'all_methods_failed_best_candidates.csv supplies the recorded lowest-G candidate for every method in each failed configuration/case, including termination reason, endpoint distance and diagnostic proxy values. These candidates are infeasible and are not included in feasible objective statistics. all_methods_failed_reason_counts.csv preserves per-run counts and constraint/endpoint summaries for every observed reason.','', 'all_methods_failed_cross_configuration_evidence.csv identifies successful saved runs for the same case, scenario and physical model under other control/search configurations. Such a witness rules out a blanket claim that no tested configuration can solve that case, but it does not establish feasibility under the original failed configuration. No witness is not a proof of unreachability. Settings, dimensions, budgets and stages remain separate.','', 'The saved failure labels do not establish whether failure was caused primarily by search stagnation, infeasible nominal dynamics, control parameterization or insufficient budget. Resolving those alternatives would require additional analysis or simulation, which this task explicitly excludes. No cases were removed.']
    (OUT/'FAILED_CASES.md').write_text('\n'.join(report)+'\n',encoding='utf8')
    dictionary=['# Data dictionary','', 'All CSV files are UTF-8. Blank numeric fields mean undefined/unavailable; zero is retained as zero. Each row represents the observation described below. Configuration and normalization registries are JSON.','', '| File basename | Row meaning |','|---|---|']
    meanings={'run_metadata.csv':'One completed optimizer run, its exact configuration and recorded timing.','final_metrics.csv':'One run; final HV/IGD+ and one selected feasible Pareto representative, or blank objective fields when no feasible front exists.','convergence.csv':'One native checkpoint of one run, indexed by exact recorded evaluations.','convergence_case_statistics.csv':'One configuration/method/normalization/checkpoint; restart means, SD and availability counts.','feasible_pareto_metrics.csv':'One stored feasible final Pareto point; original candidate_index is retained.','feasible_metric_run_statistics.csv':'One run/subset/metric, with finite observation count and descriptive statistics.','feasible_distribution_statistics.csv':'One configuration/method/subset/metric; distribution of per-run means, with candidate counts.','feasible_objective_statistics.csv':'One configuration/method/representative metric; only successful runs with available values contribute.','indicator_case_statistics.csv':'One configuration/method/normalization/indicator, without mixing reference systems.','constraint_reasons.csv':'One run/observed termination reason; all candidates of that reason summarized.','constraint_reason_summary.csv':'One configuration/method/reason, with candidate-weighted mean G.','best_constraint_candidate.csv':'One lowest-G recorded candidate per run; infeasible values are diagnostic only.','covariance_generations.csv':'One saved MOEDA model update.','covariance_clusters.csv':'One cluster within a saved MOEDA model update.','covariance_summary.csv':'One configuration/MOEDA variant, with update, cluster, underdetermination and fallback counts.','runtime_statistics.csv':'One configuration/method, with actual recorded task timing summaries.','statistical_case_means.csv':'One configuration/metric/method/vessel/case, averaged over available restarts.','wilcoxon_vessel_pairs.csv':'One matched vessel block for a particular method pair and metric.','wilcoxon_holm_rank_biserial.csv':'One paired method comparison, with sample counts, exact permutation p-value, Holm correction and signed rank-biserial effect.','friedman_vessel_blocks.csv':'One method value in a complete matched-vessel Friedman block.','friedman_tests.csv':'One configuration/metric omnibus test or explicit unavailable status.','friedman_holm_across_metrics.csv':'Friedman rows with additional within-configuration Holm correction across available metrics.'}
    for name,meaning in meanings.items():dictionary.append(f'| {name} | {meaning} |')
    dictionary+=['', '## Shared columns','', '- `n`: finite observations used in the indicated descriptive statistic; the observation unit follows the table definition.', '- `n_total_runs`, `n_feasible_runs`, `n_available_*`: denominators and conditional availability, never silently replaced by the planned sample size.', '- `sd`: sample standard deviation (ddof=1); blank with fewer than two observations. `p95`: empirical 95th percentile using NumPy default linear interpolation.', '- `hypervolume`: normalized HV, larger is better. `igd_plus`: normalized IGD+, smaller is better. `igd_available`: explicit 0/1 availability.', '- `candidate_index`: zero-based index in the recorded evaluation ledger. `evaluations`: recorded optimizer evaluation count, not generation number.', '- `arrival_time_s`: elapsed time to first arrival; not available for a failed route. `distance_m`: recorded terminal distance to goal center.', '- `constraint_G` / `G_*`: penalized scalar constraint; see README for its exact construction. `goal_excess_m`: physical excess beyond the target radius.', '- `normalization_id`: exact reference/bounds identity; join to normalization_and_references.json. Never compare raw indicator magnitudes across distinct IDs.', '- `configuration_id`: exact stage/scenario/D/population/budget/extra setting; join to configurations.json.', '- `regularization`: shrinkage coefficient, not the additive jitter. The separate additive jitter is 1e-6.', '- `raw_cluster_size`: stored pre-replacement size; `effective_cluster_size` accounts for empty-cluster replacement. `unregularized_rank_upper_bound` is not actual rank.', '- `condition_proxy`: Cholesky-diagonal ratio or diagonal-variance ratio as specified in condition_proxy_type; blank indicates Cholesky fallback.', '- `fallbacks` / `cholesky_fallback`: recorded model-update count / inferred per-cluster indicator from the recorded null Cholesky ratio; not optimizer failure.', '- `peak_process_ram_mb`: process-lifetime peak working set sampled during the run, measured by the existing code; not per-task isolated allocation.', '', 'The CSV headers provide exact machine-readable field names. task_id joins detailed tables to run metadata. Additional provenance, failed-case and reference files have descriptive English column names. No times, distances, probabilities or counts are encoded only by formatting.']
    (OUT/'DATA_DICTIONARY.md').write_text('\n'.join(dictionary)+'\n',encoding='utf8')
    # Preserve the exact postprocessing implementation in a requested text format.
    source=Path(__file__).read_text(encoding='utf8');(OUT/'POSTPROCESSING_SOURCE.md').write_text('# Postprocessing implementation\n\nThis source is included for review; paths refer to the original workspace. Commands are extract_shard 0..3, merge_extract, histories 0..3, merge_indicators, provenance, analyze, validate, and document. It reads stored arrays and never invokes the simulator or optimizer.\n\n```python\n'+source+'\n```\n',encoding='utf8')
    print('English documentation saved',flush=True)

def verify_saved_samples():
    refs=json.loads((OUT/'normalization_and_references.json').read_text());comparisons=0;maximum=0.;stages=set()
    db=sqlite3.connect(WORK/'shards/0/history.sqlite')
    for (stage,) in db.execute('SELECT DISTINCT stage FROM histories'):
        used=0
        for (body,) in db.execute('SELECT body FROM histories WHERE stage=? ORDER BY task_id',(stage,)):
            record=json.loads(zlib.decompress(body));ref=refs[record['meta']['normalization_id']]
            if ref['status']!='available' or not record['history'][-1]['front']:continue
            hs=record['history'];chosen=[hs[0],hs[len(hs)//2],hs[-1]]
            for h in chosen:
                if not h['front']:continue
                hv,igd=indicators(h['front'],ref);A=(np.asarray(h['front'])-ref['lower'])/ref['span'];R=(np.asarray(ref['reference_front'])-ref['lower'])/ref['span'];values=[]
                for start in range(0,len(R),32):values.extend(np.linalg.norm(np.maximum(A[None,:,:]-R[start:start+32,None,:],0),axis=2).min(1).tolist())
                brute=float(np.mean(values));error=abs(igd-brute);assert error<1e-12;maximum=max(maximum,error);comparisons+=1
            used+=1;stages.add(stage)
            if used>=3:break
    db.close();dump(OUT/'saved_indicator_spot_checks.json',{'nonempty_checkpoints_compared':comparisons,'stages':sorted(stages),'maximum_absolute_IGD_plus_error_against_brute_force':maximum,'tolerance':1e-12,'selection':'first three nonempty final-front tasks per stage in deterministic shard 0; first/middle/final saved checkpoints when nonempty','optimizer_or_simulator_calls':0});print('Saved indicator spot checks:',comparisons,flush=True)

def package():
    import zipfile,datetime
    assert identity(C,MAN)==RH
    counts=Counter()
    for filename in ['merged_extraction.json','merged_indicators.json','analysis.json','convergence_validation.json']:
        state=json.loads((WORK/filename).read_text());values=state.get('csv_rows',state if filename=='merged_indicators.json' else {});counts.update({k.replace('\\','/'):v for k,v in values.items()})
    entries=[];totalbytes=0
    for p in sorted(OUT.rglob('*')):
        if not p.is_file() or p.name=='package_manifest.json':continue
        assert p.suffix in ['.csv','.json','.md'],p
        h=hashlib.sha256();lines=0
        with p.open('rb') as f:
            while chunk:=f.read(4*1024*1024):h.update(chunk);lines+=chunk.count(b'\n')
        rel=p.relative_to(OUT).as_posix();entry={'path':rel,'bytes':p.stat().st_size,'sha256':h.hexdigest()}
        if p.suffix=='.csv':
            entry['data_rows']=lines-1
            if rel in counts:assert entry['data_rows']==counts[rel],(rel,entry['data_rows'],counts[rel])
        if p.suffix=='.json':json.loads(p.read_text(encoding='utf8'))
        totalbytes+=p.stat().st_size;entries.append(entry)
    manifest={'created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'run_hash':RH,'source_runs':32460,'source_evaluations':389520000,'new_optimizer_evaluations':0,'new_simulator_evaluations':0,'language':'English','payload_files':len(entries),'payload_bytes':totalbytes,'files':entries,'manifest_excludes_its_own_hash':True}
    dump(OUT/'package_manifest.json',manifest)
    archive=OUT.parent/'EXP4_SUPPLEMENTARY_DATA.zip';temp=archive.with_suffix('.zip.tmp')
    with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5,allowZip64=True) as z:
        for p in sorted(OUT.rglob('*')):
            if p.is_file():z.write(p,arcname='EXP4_SUPPLEMENTARY_DATA/'+p.relative_to(OUT).as_posix())
    with zipfile.ZipFile(temp) as z:
        assert z.testzip() is None
        assert len(z.infolist())==len(entries)+1
    os.replace(temp,archive)
    h=hashlib.sha256()
    with archive.open('rb') as f:
        while chunk:=f.read(4*1024*1024):h.update(chunk)
    dump(WORK/'package_validation.json',{'archive':str(archive),'bytes':archive.stat().st_size,'sha256':h.hexdigest(),'zip_crc_passed':True,'files':len(entries)+1,'payload_bytes':totalbytes})
    print('PACKAGE READY',archive,'bytes',archive.stat().st_size,'files',len(entries)+1,flush=True)


if __name__=='__main__':
    SHARD=None
    command=sys.argv[1]
    if command=='extract':extract()
    elif command=='extract_shard':
        SHARD=int(sys.argv[2]);WORK=WORK/'shards'/str(SHARD);OUT=WORK/'data';extract()
    elif command=='merge_extract':merge_extractions()
    elif command=='histories':histories(int(sys.argv[2]))
    elif command=='merge_indicators':merge_indicators()
    elif command=='provenance':hardware_and_provenance()
    elif command=='analyze':analyze()
    elif command=='validate':convergence_summaries_and_validation()
    elif command=='document':final_documentation()
    elif command=='spotcheck':verify_saved_samples()
    elif command=='package':package()
    elif command=='verify':WORK.mkdir(exist_ok=True);verify_indicators();print('Indicator validation passed')
