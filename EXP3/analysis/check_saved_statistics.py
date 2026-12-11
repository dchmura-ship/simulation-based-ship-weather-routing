"""Check original paired inference on one saved comparison, without simulations."""
from pathlib import Path
import ast,json,hashlib,itertools
import numpy as np
import pandas as pd
R=Path(__file__).resolve().parents[1]
for file,names in [('common.py',{'clean','dumps','digest','rng'}),('analysis_stats.py',{'holm','paired_effect'})]:
    tree=ast.parse((R/'src'/file).read_text(encoding='utf8'))
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    exec(compile(ast.Module(body=nodes,type_ignores=[]),file,'exec'))
original=json.loads((R/'results_summary/statistics_balanced.json').read_text())
chosen=next(x for x in original if x['metric']=='success')
frame=pd.read_csv(R/'results_summary/paired_case_effects.csv')
g=frame[(frame.method_a==chosen['method_a'])&(frame.method_b==chosen['method_b'])&(frame.level==chosen['level'])&(frame.metric=='success')]
c=json.loads((R/'src/config.json').read_text())['analysis']
namespace=c['statistics_namespace']+chosen['method_a']+chosen['method_b']+chosen['level']+'success'
actual=paired_effect(g['mean'],g.date,namespace,c['bootstrap'])
for key in ['effect','ci95','p','cluster_ci95']:
    np.testing.assert_allclose(actual[key],chosen[key],rtol=1e-10,atol=1e-10)
np.testing.assert_allclose(holm([x['p'] for x in original]),[x['p_holm_36'] for x in original],rtol=1e-12,atol=1e-12)
print('Saved arrival-success comparison reproduced; all 36 original Holm adjustments verified. No simulations.')
