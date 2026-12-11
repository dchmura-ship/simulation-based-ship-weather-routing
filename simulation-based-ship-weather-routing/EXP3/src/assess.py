"""Produce an evidence-based gate; never run the full experiment."""
import sys,time,datetime
import numpy as np
import pandas as pd
from common import ROOT,read,atomic,digest,source_fingerprint,sha
from storage import Store

def assess(pilot):
    pilot=ROOT/pilot if not str(pilot).startswith(str(ROOT)) else pilot
    from pathlib import Path
    pilot=Path(pilot);config=read(ROOT/'config.json');tests=read(ROOT/'validation/tests.json');audit=read(ROOT/'audit/summary.json');budget=read(ROOT/'validation/budget_design.json')
    progress=read(pilot/'progress.json');numeric=pd.read_csv(pilot/'tables/numerical_convergence.csv');cost=progress['costs'];nom=read(pilot/'nominal_frozen.json')['nominal'];cases=len({x['case_id'] for x in nom});restarts=len({x['restart'] for x in nom})
    times={phase:v['seconds']/max(v['tasks'],1) for phase,v in cost.items()}
    # Calibrate full optimizer with design's largest budget, not the short pilot budget.
    largest=[x['wall_s'] for x in budget['rows'] if x['budget']==config['optimization']['budget']]
    times['optimization']=max(float(np.mean(largest)),times.get('optimization',0))
    times['report']=times.get('report',120)*30*10/max(cases*restarts,1)
    n=30*10;count={'prepare':1,'optimization':3*n,'mc':9*n*301,'diagnostics':9*n,'report':1}
    max_calls=3*n*config['optimization']['budget']+9*n*301+9*n*14
    # Include measured orchestration/checkpoint overhead, not just kernel time.
    overhead=max(0,progress['active_total_s']-sum(v['seconds'] for v in cost.values()))
    overhead_per_task=overhead/max(progress['completed_tasks'],1)
    times['_overhead_per_task']=overhead_per_task
    atomic(ROOT/'validation/timing.json',times)
    seconds=sum(times.get(k,1)*v for k,v in count.items())+overhead_per_task*sum(count.values())
    blockers=[]
    if tests.get('code_files')!={p.name:sha(p) for p in ROOT.glob('*.py')}:blockers.append('Kod zmieniono po ostatnich testach.')
    if digest(read(pilot/'config.json'))!=digest(config):blockers.append('Pilot wykonano na innej konfiguracji.')
    current_audit=read(ROOT/'audit/environment.json')
    if any(current_audit[k]['sha256']!=sha(config['data'][k]) for k in ['waves','currents','wind']):blockers.append('Audyt dotyczy innych danych środowiskowych.')
    if not tests['passed']:blockers.append('Nie wszystkie testy przeszły.')
    if audit['accepted']!=30:blockers.append('Kohorta nie ma 30 zaakceptowanych przypadków.')
    if not budget['accepted'] or budget['budget']!=config['optimization']['budget']:blockers.append('Budżet nie spełnia wcześniej ustalonej reguły plateau we wszystkich metodach i trasach projektowych.')
    if numeric.empty or not numeric['pass'].all():blockers.append('Nie wszystkie zamrożone sekwencje spełniają tolerancję zbieżności 30→15 s.')
    if progress['percent']!=100:blockers.append('Pilot nie zakończył całego planu.')
    for name in ['independent_oracle.json','engine_benchmark.json']:
        path=ROOT/'validation'/name
        if not path.exists() or not all(x.get('passed',x.get('identical',False)) for x in read(path)):blockers.append('Niezaliczona dodatkowa walidacja: '+name)
    resume_file=ROOT/'validation/resume_integration.json'
    if not resume_file.exists() or not read(resume_file).get('passed'):blockers.append('Brak zaliczonego testu wznowienia całego pilota bez podwójnych ocen.')
    # Physical calibration is explicitly outside this permitted reference-vessel study.
    provenance=source_fingerprint(config)
    gate={'ready':not blockers,'technical_tests_passed':tests['passed'],'configuration':digest(config),'fingerprint':provenance['fingerprint'],'blockers':blockers,'pilot':str(pilot),'estimated_full_s':seconds,'planning_range_s':[seconds*.5,seconds*2],'full_started':False}
    atomic(ROOT/'readiness.json',gate)
    manifest={'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'execution_provenance':provenance,'source_audit':read(ROOT/'audit/source_audit.json'),'data_audit':read(ROOT/'audit/environment.json'),'raw_archives':read(ROOT/'audit/ais_archives.json'),'documentation':{p.name:sha(p) for p in ROOT.glob('*.md')},'dependencies':(ROOT/'requirements.txt').read_text()}
    rows=['# Pilotaż techniczny i decyzja dopuszczenia','',f"Testy: **{tests['run']-tests['failures']-tests['errors']}/{tests['run']}**. Kohorta: **{audit['accepted']}/30**. Kontrole numeryczne: **{int(numeric['pass'].sum())}/{len(numeric)}**.",'',f"Pełna seria: **NIE URUCHOMIONA**. Gotowość pełnego zakresu instrukcji: **{'TAK' if gate['ready'] else 'NIE'}**.",'','## Konkretne ograniczenia dopuszczenia','',*['- '+x for x in blockers],'','## Koszt','',f"Pilot: {progress['active_total_s']/60:.1f} min aktywnych, CPU {progress['cpu_total_s']/60:.1f} min, próbkowane maksimum RSS {progress['sampled_rss_peak_mib']:.0f} MiB; {progress['completed_simulator_calls']} zakończonych ocen symulatora. Projekt budżetu kosztował dodatkowo {sum(x['wall_s'] for x in budget['rows'])/60:.1f} min i {sum(x['calls'] for x in budget['rows'])} ocen (nie zawiera wstępnego testu 256).",'',f"Plan przy {config['optimization']['budget']} ocenach, 30 trasach i 10 restartach: maksymalnie {max_calls:,} ocen; szacunek **{seconds/3600:.1f} h ({seconds/86400:.1f} dni)** przy {config['execution']['workers']} workerach kompilowanego silnika. Zakres planistyczny **{seconds*.5/3600:.1f}–{seconds*2/3600:.1f} h**. Obejmuje przygotowanie, optymalizację z seedem, do 812700 MC, diagnostykę i raporty. To koszt hipotetycznego pełnego planu w obecnym modelu, nie obietnica terminu ani zgoda na uruchomienie.",'','## Projekt budżetu','', '|Przypadek|Metoda|Budżet|Wykonalne|Balanced|HV nominalny|Czas s|','|---|---|---:|---|---:|---:|---:|']
    for x in budget['rows']:rows.append(f"|{x['case_id']}|{x['method']}|{x['budget']}|{x['feasible']}|{x['score']}|{x['hv']}|{x['wall_s']:.1f}|")
    rows+=['',f"Nie dobierano budżetu ani reprezentantów po wynikach testowego MC. Projekt używa oddzielnych strumieni nominalnych. Pilot używa {config['pilot']['mc_scenarios']} scenariuszy/poziom i odrębnego strumienia projektowego; nie jest inferencją publikacyjną. Pełny Monte Carlo testowy pozostaje niewykonany.",'', '## Odtwarzalność i materiały','',f"Wyniki technicznego pilota: `{pilot.relative_to(ROOT)}`. Tabele raw/summary/statystyki/kwantyle, mapy i przebiegi sterowań znajdują się w tables/ i plots/. Statystyka przy dwóch trasach jest wyłącznie demonstracją mechanizmu. Dziennik progress.jsonl pokazuje historię ETA i rzeczywisty czas; po końcu ETA=0.",'','Paliwo dotyczy modelu referencyjnego. Brak kalibracji konkretnego statku, pełnej dynamiki fal i siły wiatru, niezależnej maski lądu/batymetrii. Kwantyfikacja ekspozycji Hs² nie jest miarą prawdopodobieństwa wypadku.','', '## Co pozostaje','', 'Model falowy jest referencyjny i ma ograniczony zakres stosowalności opisany w MODEL.md. Do walidacji fizycznej potrzebne są parametry rzeczywistego kadłuba i próby morskie. Przy niezaliczonym plateau należy zaplanować rozszerzony projekt budżetu na danych projektowych, bez wglądu w przyszły testowy MC. Nie zmieniać ręcznie flagi ready.']
    (ROOT/'PILOT_REPORT.md').write_text('\n'.join(rows),encoding='utf8')
    manifest['documentation']={p.name:sha(p) for p in ROOT.glob('*.md')};atomic(ROOT/'MANIFEST.json',manifest)
    print(gate)

if __name__=='__main__':assess(sys.argv[1])
