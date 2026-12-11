"""Recalculate original primary paired inference from saved case effects."""
import ast,itertools,json
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
tree=ast.parse((ROOT/'src/exp2/report.py').read_text(encoding='utf8'))
functions=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ['paired_inference','holm']]
exec(compile(ast.Module(body=functions,type_ignores=[]),'original exp2.report functions','exec'))
if __name__=='__main__':
    c=json.loads((ROOT/'src/config.json').read_text())['analysis']
    effects=pd.read_csv(ROOT/'results_summary/paired_case_effects.csv')
    runs=pd.read_csv(ROOT/'results_summary/runs.csv')
    group=runs.drop_duplicates('case_id').set_index('case_id').variability_group
    result=holm({k:paired_inference(effects[k],c['bootstrap_replicates'],c['bootstrap_seed'],effects.case_id.map(group)) for k in c['formal_endpoints']})
    original=json.loads((ROOT/'results_summary/statistics.json').read_text())['primary']
    def compare(a,b):
        if isinstance(a,dict):
            assert a.keys()==b.keys()
            for k in a:compare(a[k],b[k])
        elif isinstance(a,(float,int,list)):np.testing.assert_allclose(a,b,rtol=1e-12,atol=1e-12)
        else:assert a==b,(a,b)
    compare(result,original)
    out=ROOT/'results_summary/recomputed_statistics';out.mkdir(exist_ok=True)
    (out/'primary.json').write_text(json.dumps(result,indent=2))
    print('Original EXP2 primary statistics reproduced (tolerance 1e-12).')
