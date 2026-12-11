"""Tiny deterministic checks of original saved-result indicator functions only."""
import ast,json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'results_summary/indicator_verification'
WORK.mkdir(exist_ok=True)
source=ROOT/'analysis/exp4_supplementary.py'
tree=ast.parse(source.read_text(encoding='utf8'))
names={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
# Export function definitions only: no module-level filesystem or simulator imports.
exec(compile(ast.Module(body=list(names.values()),type_ignores=[]),str(source),'exec'))
if __name__=='__main__':
    verify_indicators()
    print('Original EXP4 HV/IGD+ small indicator unit checks passed; no optimization or simulation.')
