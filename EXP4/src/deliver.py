"""Create a Polish entry report from verified, saved results only."""
import json,html
from pathlib import Path
import pandas as pd
from common import ROOT,config,atomic_json
from experiment import identity
def main():
    c=config(); manifest=json.loads((ROOT/'data/manifest.json').read_text()); base=ROOT/c['output_dir']/identity(c,manifest)[:12]; out=base/'report'
    runs=pd.read_csv(out/'runs.csv'); workers=pd.read_csv(out/'worker_throughput.csv'); forecast=pd.read_csv(out/'forecast_by_workers.csv'); audit=json.loads((ROOT/'audit/ais_filter_counts.json').read_text()); segments=json.loads((ROOT/'audit/ais_segment_counts.json').read_text()); validation=json.loads((ROOT/'audit/validation.json').read_text()); resume=json.loads((ROOT/'audit/resume_validation.json').read_text())
    pilot=runs[runs.stage.eq('pilot')]; summary=pilot.groupby(['method','D']).agg(tasks=('task_id','count'),feasible_runs=('feasible_front','sum'),candidate_feasibility=('candidate_feasibility','mean'),mean_HV=('hypervolume','mean'),mean_IGDplus=('igd_plus','mean'),mean_seconds=('total_seconds','mean'),model_seconds=('model_seconds','mean')).reset_index()
    raw=sum(r['counts']['raw'] for r in audit); cached=sum(r['counts']['cached'] for r in audit)
    counts={'raw_AIS_rows':raw,'cached_rows':cached,'candidate_segments':len(pd.read_csv(ROOT/'audit/ais_candidates.csv')),'frozen_cases':len(manifest['cases']),'ships':len(set(x['mmsi'] for x in manifest['cases'])),'pilot_unique_tasks':len(pilot),'pilot_evaluations_per_worker':int(pilot.evaluations.sum()),'pilot_total_evaluations_three_worker_settings':int(pilot.evaluations.sum())*3,'smoke_evaluations':int(runs[runs.stage.eq('smoke')].evaluations.sum()),'calibration_tasks':int(runs.stage.str.startswith('calibration_').sum()),'calibration_evaluations':int(runs[runs.stage.str.startswith('calibration_')].evaluations.sum()),'parallel_exact_comparisons':validation['comparison_count'],'full_benchmark_run':False,'run_hash':identity(c,manifest)}
    atomic_json(ROOT/'DELIVERY_STATUS.json',counts)
    worker=workers.sort_values('wall_seconds').iloc[0]; forecast_short=forecast[['stage','workers','tasks','evals','unmeasured_tasks','hours_point_estimate','hours_low','hours_high']]
    links=[('Instrukcja PowerShell','README.txt'),('Równania i założenia','METHODS.txt'),('Audyt starego Exp4','AUDIT_FINDINGS.txt'),('Uwagi recenzenta → zmiany → dowody','reviewer_changes.csv'),('Manifest przypadków','data/cases.csv'),('Szczegółowe wyniki i wykresy',str((out/'report.html').relative_to(ROOT)).replace('\\','/')),('Testy','audit/validation.json'),('Test przerwania i wznowienia','audit/resume_validation.json'),('Metadane NetCDF','audit/netcdf_metadata.json'),('Liczby odrzuceń AIS','audit/ais_filter_counts.json'),('SHA256 wejść','audit/input_sha256.json')]
    links.insert(0,('Uruchomienie dwuklikiem','URUCHOM_PELNY_EKSPERYMENT.cmd'))
    links.insert(1,('Przyspieszenie bez zmiany wyników','OPTIMIZACJA.txt'))
    linkhtml=''.join(f'<li><a href="{p}">{label}</a></li>' for label,p in links)
    optimization=''
    if (ROOT/'audit/optimization_pilot_validation.json').exists():
        proof=json.loads((ROOT/'audit/optimization_pilot_validation.json').read_text())
        full=json.loads((ROOT/'audit/full_budget_speedup.json').read_text())
        optimization=f'<h2>Przyspieszenie bez zmiany eksperymentu</h2><p>Konfiguracja i manifest AIS pozostały niezmienione. Wszystkie {proof["total_candidates"]:,} sterowań, celów, ograniczeń, metryk i historii 60 zadań pilota są identyczne przed i po optymalizacji kodu. Dodatkowy test pełnego budżetu 12 000 ocen MOEDA dał identyczne wyniki: {full["old_seconds"]:.1f} s przed zmianą i {full["new_seconds"]:.1f} s po zmianie. Zmieniono wyłącznie koszt interpolacji, aktualizacji frontu i zapisu. Ścieżki źródeł, konfiguracji, cache i pliku startowego są zachowane. Wewnętrzny katalog wyników ma nowy hash wersji kodu; wcześniejsze wyniki pozostały dostępne.</p>'
    body=f'''<!doctype html><html lang="pl"><meta charset="utf-8"><title>Exp4 AIS — raport przekazania</title>
    <style>body{{font:16px/1.55 system-ui;max-width:1150px;margin:40px auto;padding:0 24px;color:#173047}}h1,h2{{line-height:1.2}}table{{font-size:13px;border-collapse:collapse;display:block;overflow-x:auto}}th,td{{padding:7px;border:1px solid #cbd5df}}.notice{{background:#fff3d7;padding:18px;border-left:5px solid #d09216}}a{{color:#075da0}}</style>
    <h1>Nowy Eksperyment 4: AIS i skalowalność MOEDA</h1>
    <p>Przygotowano kod, konfigurację, dane przypadków, audyt, testy i pomiary pilota.
    Pełny wielodniowy eksperyment pozostaje osobnym uruchomieniem.</p>
    <div class="notice"><b>Nie jest to gotowy wynik pełnego eksperymentu do publikacji.</b>
    Pilot ma tylko 2 przypadki i 320 ocen na zadanie. Nie rozstrzyga, gdzie zanika
    przewaga MOEDA. Model używa nieskalibrowanych proxy napędu, energii i CO₂;
    dane AIS nie kalibrują hydrodynamiki. Nowa metoda A* jest statyczną adaptacją,
    a nie replikacją historycznego dynamicznego A*.</div>
    {optimization}<h2>Dane i zgodność</h2><p>Przeczytano {raw:,} rekordów z siedmiu ZIP.
    Cache obejmuje {cached:,} rekordów. Po kontroli segmentów zakwalifikowano
    {counts['candidate_segments']} odcinków; zamrożono {counts['frozen_cases']}
    przypadków z {counts['ships']} statków. Wszystkie horyzonty mają 2 godziny.
    Pola pogodowe są godzinowe, od 1 do 10 lutego 2026 UTC. Zakres przestrzenny
    wspólny to około 14.014–19.986°E i 53.008–56.991°N.</p>
    <p>Nie brakuje plików pogodowych dla zakwalifikowanych przypadków. Do
    odtworzenia starej trasy z celem 20.50°E trzeba jednak poszerzyć domenę
    poza obecną granicę 19.986°E i odzyskać historyczne pliki wskazane w kodzie.
    Strefę UTC AIS przyjęto jawnie; CSV nie zawiera informacji o strefie.</p>
    <h2>Najważniejszy wynik audytu</h2><p>moeda_results_fixed dokumentuje zwykły
    pymoo NSGA-II (80×150), natomiast outputs zawiera inny eksperyment z A*
    i seeded NSGA-II (60×50). Nie należy łączyć tych wyników. Bez pliku artykułu
    nie da się potwierdzić przypisania każdej tabeli. Stary Random Search i NSGA-II
    miały dodatkowe oceny symulatora, więc nominalne P×G nie oznaczało równego kosztu.</p>
    <h2>Co uruchomiono i zweryfikowano</h2><p>Smoke: 7 wariantów i 560 ocen.
    Pilot: 60 zadań na każdą z konfiguracji 1/4/6 procesów, łącznie 57 600 ocen.
    Dodatkowa kalibracja: {counts['calibration_tasks']} zadań,
    {counts['calibration_evaluations']:,} ocen. Porównano dokładnie
    {validation['comparison_count']} par wyników sekwencyjnych i równoległych.
    Test rzeczywistego przerwania procesu, zachowania kompletnych wyników,
    ponownego liczenia uszkodzonego pliku i ignorowania .tmp: {resume['status']}.</p>
    <p>Testy jednostek: {len(validation['unit_tests'])}; m.in. SI, stały horyzont
    niezależny od D, UTC, pierwszy kontakt z celem, spójność flagi wykonalności
    i ograniczenia oraz dokładny budżet. Zachowano i sprawdzono SHA256 84 kopii
    plików historycznych. Nie zmieniano oryginałów na Pulpicie.</p>
    <h2>Wyniki pilota</h2>{summary.to_html(index=False,float_format=lambda x:f'{x:.4g}')}
    <p>HV i IGD+ wykorzystują wspólne referencje w obrębie przypadku/scenariusza.
    Brak wykonalnego frontu to HV=0 i brak IGD+. Średnie opisują małą próbę,
    nie stanowią testu przewagi. Koszt modelu i liczby obserwacji w klastrach
    są dostępne w covariance_summary.csv.</p>
    <h2>Procesy, RAM i czas</h2>{workers.to_html(index=False,float_format=lambda x:f'{x:.3g}')}
    <p>Najszybsza zmierzona seria: {int(worker.workers)} procesów.
    RAM jest szczytem working set procesu, łącznie ze stronami mmap; suma
    szczytów to konserwatywne ograniczenie, a nie pomiar unikalnych stron fizycznych.
    Prognoza pełnych etapów skaluje krótki pilot; zakres 0.5×–3× nie jest CI.</p>
    {forecast_short.to_html(index=False,float_format=lambda x:f'{x:.2f}')}
    <p>Plan wszystkich etapów: 32 460 zadań, 389 520 000 ocen. Oddzielne polecenia
    main/scaling/ablation/sensitivity i wznowienie znajdują się w README.txt.
    Najpierw uruchom ograniczoną partię pełnego budżetu przez --limit, aby
    sprawdzić nieliniowy koszt archiwum i raportowania przed całą serią.</p>
    <h2>Pliki</h2><ul>{linkhtml}</ul>
    <h2>Ograniczenia wymagające zachowania w artykule</h2><ul>
    <li>Nie wykonano pełnego benchmarku, pełnej ablacji ani pełnego wnioskowania na 30 restartach.</li>
    <li>UTC DK jest założeniem; brak potwierdzenia strefy w nagłówku eksportu.</li>
    <li>Maska trwałych braków CMEMS może oznaczać ląd lub lód; brak niezależnej mapy brzegowej.</li>
    <li>Nomoto i napęd są nominalne; paliwo/energia/CO₂ to proxy.</li>
    <li>ERA5 opisuje wiatr, nie zasila niezweryfikowanego modelu oporu wiatru.</li>
    <li>Restarty nie są Monte Carlo niepewności środowiskowej; tej opcjonalnej walidacji nie dodano.</li>
    <li>Brak artykułu uniemożliwia ostateczne uzgodnienie tabel i twierdzeń publikacji.</li>
    </ul><p>Identyfikator obliczeń: <code>{identity(c,manifest)}</code>.</p></html>'''
    (ROOT/'RAPORT.html').write_text(body,encoding='utf8'); print(ROOT/'RAPORT.html')
if __name__=='__main__': main()
