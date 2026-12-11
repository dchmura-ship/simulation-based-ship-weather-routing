"""Supplementary short timings for dimensions and ablations missing in core pilot."""
import argparse,json,time
from common import ROOT,config,digest,atomic_json
from experiment import identity,worker,read_result,task_plan
def main():
    c=config(); manifest=json.loads((ROOT/'data/manifest.json').read_text()); out=ROOT/c['output_dir']/identity(c,manifest)[:12]/'calibration_w1'; out.mkdir(parents=True,exist_ok=True)
    source=task_plan(c,manifest,'full'); tasks=[]; seen=set()
    for t in source:
        if t['case']['case_id']!=manifest['cases'][0]['case_id'] or t['restart']!=0 or t['scenario']!='full': continue
        key=(t['stage'],t['method'],t['D'],t['population'],json.dumps(t['extra'],sort_keys=True))
        if key in seen: continue
        seen.add(key)
        if t['stage']=='main' or (t['stage']=='scaling' and t['D'] in c['pilot']['dimensions']) or (t['stage']=='ablation' and t['method'] not in ['MOEDA_NOELITE','MOEDA_NOARCHIVE']) or t['stage']=='sensitivity_budget': continue
        t=dict(t); t['stage']='calibration_'+t['stage']; t['budget']=480; t['task_id']=digest({k:v for k,v in t.items() if k!='task_id'})[:20]; tasks.append(t)
    print(f'Supplementary calibration: {len(tasks)} tasks x480 evaluations',flush=True); start=time.perf_counter()
    for i,t in enumerate(tasks):
        path=out/(t['task_id']+'.json.gz')
        if path.exists() and read_result(path).get('complete'): continue
        r=worker(t,c,identity(c,manifest),str(out)); print(f'{i+1}/{len(tasks)} {t["stage"]} {t["method"]} D={t["D"]} seconds={r["worker_total_seconds"]:.2f}',flush=True)
    atomic_json(out/'timing.json',{'seconds':time.perf_counter()-start,'tasks':len(tasks)})
if __name__=='__main__': main()
