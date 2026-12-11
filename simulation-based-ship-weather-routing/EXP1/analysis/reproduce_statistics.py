"""Invoke the original statistics function on saved records; no simulations."""
import ast,itertools,json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pandas as pd
from scipy.stats import friedmanchisquare,wilcoxon
ROOT=Path(__file__).resolve().parents[1]
tree=ast.parse((ROOT/'src/run_full.py').read_text(encoding='utf8'))
function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='statistics')
m=SimpleNamespace(SCENARIOS=['full','waves','currents'])
exec(compile(ast.Module(body=[function],type_ignores=[]),'original run_full.statistics','exec'))
if __name__=='__main__':
    out=ROOT/'results_summary/recomputed_statistics';out.mkdir(exist_ok=True)
    # Match the original aggregate(): use unrounded JSON records, not a CSV round trip.
    records=json.loads((ROOT/'results_summary/results.json').read_text())
    frame=pd.DataFrame([dict(r,fuel=r['F'][0],time_s=r['F'][1],exposure=r['F'][2]) for r in records])
    statistics(frame,out,90)
    for name in ['friedman.csv','wilcoxon_holm.csv']:
        pd.testing.assert_frame_equal(pd.read_csv(out/name),pd.read_csv(ROOT/'results_summary'/name),check_exact=False,rtol=1e-12,atol=1e-12)
    print('Original EXP1 statistical function reproduced both saved tables (tolerance 1e-12).')
