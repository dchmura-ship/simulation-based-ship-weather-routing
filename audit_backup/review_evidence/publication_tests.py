from pathlib import Path
import shutil,subprocess,json,time,hashlib,os
R=Path('outputs/publication_review/simulation-based-ship-weather-routing').resolve()
T=Path('work/publication/test_copy').resolve()
assert not T.exists()
shutil.copytree(R,T)
python=Path('C:/Users/dchmu/Desktop/ICCS2027_NAPRAWIONE_SCIEZKI/iccs2027/.venv/Scripts/python.exe')
scripts=['tools/verify_counts.py','EXP1/analysis/reproduce_statistics.py','EXP2/analysis/reproduce_statistics.py','EXP3/analysis/check_saved_statistics.py','EXP4/tests/check_indicators.py','EXP4/visualization/rebuild_saved_report.py']
results=[]
for script in scripts:
 start=time.monotonic();p=subprocess.run([str(python),script],cwd=T,capture_output=True,text=True,encoding='utf8',errors='replace',env={**os.environ,'PYTHONIOENCODING':'utf8','MPLBACKEND':'Agg','PYTHONDONTWRITEBYTECODE':'1'})
 result={'script':script,'exit_code':p.returncode,'seconds':round(time.monotonic()-start,3),'stdout':p.stdout.replace(str(T),'<test-copy>'),'stderr':p.stderr.replace(str(T),'<test-copy>')}
 results.append(result);Path('work/publication/test_results.json').write_text(json.dumps(results,indent=2),encoding='utf8');print(script,p.returncode,round(time.monotonic()-start,2),flush=True)
 if p.returncode:print(p.stderr[-1500:],flush=True)
# Compare regenerated original scientific tables, ignoring presentation-only PNG/PDF timestamps.
comparison=[]
for rel in ['EXP1/results_summary/recomputed_statistics/friedman.csv','EXP1/results_summary/recomputed_statistics/wilcoxon_holm.csv','EXP2/results_summary/recomputed_statistics/primary.json','EXP4/results_summary/rebuilt_report/descriptive_statistics.csv','EXP4/results_summary/rebuilt_report/ship_bootstrap_ci.csv','EXP4/results_summary/rebuilt_report/paired_ship_hv_tests_holm.csv','EXP4/results_summary/rebuilt_report/case_summary.csv']:
 original=Path('outputs/SIMPAT_Reproducibility_Repository')/rel;new=T/rel
 comparison.append({'path':rel,'byte_identical':new.exists() and new.read_bytes()==original.read_bytes()})
Path('work/publication/table_comparisons.json').write_text(json.dumps(comparison,indent=2));print('COMPARISONS',comparison,flush=True)
