import ast,json,hashlib,shutil
from pathlib import Path
import pandas as pd
from common import ROOT,atomic_json,config

def main():
    c=config(); project=Path(c['source_root'])/'2 publikacja'; old=project/'4 eksperyment/3 wersja wrzucona do pracy'; matches=[]
    for p in project.rglob('*.py'):
        text=p.read_text(encoding='utf8',errors='replace')
        for i,line in enumerate(text.splitlines(),1):
            if any(term in line.lower() for term in ['def astar','def run_astar','seeded','nsga_seeded','a_star']): matches.append({'file':str(p),'line':i,'text':line[:500]})
    atomic_json(ROOT/'audit/graph_seeding_search.json',matches)
    for name in ['moeda_results_fixed','outputs']:
        dest=ROOT/'legacy'/name
        if not dest.exists(): shutil.copytree(old/name,dest)
    source=(ROOT/'legacy/moeda_benchmark_fixed.py').read_text(encoding='utf8'); tree=ast.parse(source)
    calls=[{'function':n.func.id if isinstance(n.func,ast.Name) else ast.unparse(n.func),'line':n.lineno} for n in ast.walk(tree) if isinstance(n,ast.Call) and ('simulate' in ast.unparse(n.func) or 'evaluate_population' in ast.unparse(n.func))]
    atomic_json(ROOT/'audit/legacy_evaluation_callsites.json',calls)
    rows=[{'method':'MOEDA','optimization':12000,'callback':0,'final_ranking':80,'indicators':0,'total':12080,'formula':'P*G+P; last generated population evaluated outside optimization timer'}, {'method':'NSGA2','optimization':12000,'callback':12000,'final_ranking':80,'indicators':0,'total':24080,'formula':'nominal P*G + callback population per generation + P; actual evaluator may differ with duplicate elimination; historical exports lack n_eval'}, {'method':'RANDOM','optimization':36000,'callback':0,'final_ranking':80,'indicators':0,'total':36080,'formula':'3*P*G+P; new P evaluated then combined 2P re-evaluated'}]
    pd.DataFrame(rows).to_csv(ROOT/'audit/legacy_evaluation_budgets.csv',index=False)
    exports=pd.read_csv(old/'moeda_results_fixed/moeda_full_results.csv'); conf=json.loads((old/'moeda_results_fixed/moeda_experiment_config.json').read_text())
    atomic_json(ROOT/'audit/legacy_provenance.json',{'configured_algorithms':conf['config']['algorithms'],'exported_algorithms':exports.algorithm.unique().tolist(),'rows':len(exports),'runs':exports.groupby(['algorithm','scenario']).size().to_dict().__str__(),'source_sha256':hashlib.sha256(source.encode()).hexdigest(),'article_match_status':'Exports/config support standard pymoo NSGA2, not seeded NSGA2. Manuscript not supplied: exact mapping to article tables cannot be proven.','historical_graph_source':str(project/'2 eksperyment z grafem 2 publikacja/19 wersja codex wyniki - 2 eksperyment wrzucony do pracy/test22.py'),'new_graph_variant':'ASTAR_STATIC_NSGA2: adapted static graph at start UTC; not claimed identical to dynamic historical A*'})
    mixed=(old/'outputs/Nowy Dokument tekstowy.txt').read_text(encoding='utf8')
    atomic_json(ROOT/'audit/mixed_outputs_warning.json',{'file':str(old/'outputs/Nowy Dokument tekstowy.txt'),'contains_seeded_nsga': 'nsga_seeded' in mixed,'methodology_excerpt':mixed[mixed.find('METHODOLOGY NOTES'):mixed.find('METHODOLOGY NOTES')+1100],'finding':'outputs contains a different A*/seeded/unseeded/random experiment, P=60 G=50; it is not an export of moeda_benchmark_fixed.py (P=80 G=150). Do not merge these two result families.'})
    print('Legacy audit complete')
if __name__=='__main__': main()
