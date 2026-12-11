"""Reproduce the source hashes and quantitative comparison of completed Exp2 graphs."""
from pathlib import Path
import pandas as pd
from common import ROOT,read,sha,atomic

def run():
    config=read(ROOT/'config.json');base=Path(config['data']['ais_dir']).parent
    old=base/'2 publikacja'/'3 eksperyment 2 publikacja'/'codex po zmianach wyszedł dodany do pracy'
    exp2=Path(config['data']['exp2_prepared']).parent
    sources=list(base.glob('*.pdf'))+[old/'test33.py']+list((old/'aco-nsga2').glob('*.csv'))
    sources+=list(exp2.glob('*.md'))+list((exp2/'runs/full_20261117T142539658150Z').glob('*.csv'))
    graphs=pd.read_csv(exp2/'runs/full_20261117T142539658150Z/graph_paired_differences.csv')
    previous=read(ROOT/'audit/source_audit.json')
    previous['files'].update({str(p):{'sha256':sha(p),'bytes':p.stat().st_size} for p in sources})
    previous.update(exp2_graph_pairs=len(graphs),exp2_graph_delta_max=graphs[['vertex_hausdorff_m','fuel_delta_kg','time_delta_s','exposure_delta_s']].abs().max().to_dict())
    atomic(ROOT/'audit/source_audit.json',previous)

if __name__=='__main__':run()
