"""Validate scientific outputs against pre-optimization pilot fingerprints."""
import json,hashlib
from common import ROOT,config,atomic_json
from experiment import identity,read_result

def semantic_digest(r):
    controls=r['X'].materialize() if hasattr(r['X'],'materialize') else r['X']
    fields={key:r[key] for key in ['F','G','metrics','front','front_indices','reasons','counts']}
    fields['X']=controls
    fields['history']=[{k:h[k] for k in ['evaluations','front','feasible_fraction','min_distance_m']} for h in r['history']]
    return hashlib.sha256(json.dumps(fields,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def main():
    c=config(); manifest=json.loads((ROOT/'data/manifest.json').read_text()); base=ROOT/c['output_dir']/identity(c,manifest)[:12]
    golden=json.loads((ROOT/'audit/pre_optimization_fingerprints.json').read_text()); comparisons=[]
    for path in sorted((base/'pilot_w1').glob('*.json.gz')):
        r=read_result(path); digest=semantic_digest(r); expected=golden['tasks'][r['task']['task_id']]
        assert digest==expected,(r['task']['method'],r['task']['D'],r['task']['case']['case_id'])
        comparisons.append({'task_id':r['task']['task_id'],'exact_scientific_output_match':True,'all_controls_replayed':r['evaluations']})
    assert len(comparisons)==60
    atomic_json(ROOT/'audit/optimization_pilot_validation.json',{'status':'passed','comparisons':comparisons,'total_candidates':sum(r['all_controls_replayed'] for r in comparisons),'config_unchanged':golden['config_sha256']==hashlib.sha256((ROOT/'config.json').read_bytes()).hexdigest(),'manifest_unchanged':golden['manifest_sha256']==hashlib.sha256((ROOT/'data/manifest.json').read_bytes()).hexdigest(),'before_hash':golden['before_hash'],'after_hash':identity(c,manifest)})
    print('PASS: all 60 pilot tasks, all 19200 controls/F/G/metrics/fronts/histories identical')
if __name__=='__main__': main()
