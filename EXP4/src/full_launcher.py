"""Double-click entry point; does not change the benchmark or its identity."""
import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime
import json
import csv
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent

def check():
    from common import config
    from experiment import identity
    c=config(); manifest=json.loads((ROOT/'data/manifest.json').read_text(encoding='utf8'))
    expected=json.loads((ROOT/'DELIVERY_STATUS.json').read_text(encoding='utf8'))['run_hash']
    actual=identity(c,manifest)
    if actual!=expected:
        raise RuntimeError('Kod, konfiguracja, manifest lub biblioteki zmienily sie od pilota. Najpierw ponownie zweryfikuj plan; nie uruchamiam innego eksperymentu niejawnie.')
    metadata=ROOT/'cache/environment/metadata.json'
    data=json.loads(metadata.read_text(encoding='utf8'))
    for field in data['fields']:
        for suffix in ['.npy','_persistent_mask.npy']:
            if not (metadata.parent/(field+suffix)).is_file(): raise FileNotFoundError(field+suffix)
    if len(manifest['cases'])!=12: raise RuntimeError('Unexpected case count')
    return c,actual

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--check',action='store_true'); args=parser.parse_args()
    c,run_hash=check()
    print('Sprawdzenie kodu, bibliotek, 12 przypadkow AIS i cache pogody: OK',flush=True)
    print('Pelny plan: 32 460 zadan, 389 520 000 ocen, 6 procesow.',flush=True)
    forecast_path=ROOT/c['output_dir']/run_hash[:12]/'report/forecast_by_workers.csv'
    with forecast_path.open(encoding='utf8') as f: forecast=[row for row in csv.DictReader(f) if int(row['workers'])==6]
    hours=sum(float(row['hours_point_estimate']) for row in forecast)
    low=sum(float(row['hours_low']) for row in forecast); high=sum(float(row['hours_high']) for row in forecast)
    print(f'Prognoza aktualnego pilota: {hours:.1f} godzin / {hours/24:.1f} dni pracy bez przerw.',flush=True)
    print(f'Orientacyjny zakres {low/24:.1f}-{high/24:.1f} dni; rzeczywisty koszt moze byc inny.',flush=True)
    print('Ponowne uruchomienie pomija tylko kompletne, zgodne wyniki.',flush=True)
    if args.check:
        print('TEST OK. Nie uruchomiono obliczen.'); return
    mutex=None
    kernel=ctypes.windll.kernel32 if os.name=='nt' else None
    if kernel:
        kernel.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
        kernel.CreateMutexW.restype=wintypes.HANDLE
        mutex=kernel.CreateMutexW(None,False,'Local\\Exp4AIS_'+run_hash[:20])
        if not mutex: raise ctypes.WinError()
        if kernel.GetLastError()==183:
            kernel.CloseHandle.argtypes=[wintypes.HANDLE]; kernel.CloseHandle(mutex)
            print('Ten eksperyment jest juz uruchomiony. Drugiej kopii nie uruchamiam.'); return
        kernel.SetThreadExecutionState.argtypes=[wintypes.DWORD]
        kernel.SetThreadExecutionState.restype=wintypes.DWORD
        kernel.SetThreadExecutionState(0x80000001)  # Keep system awake, allow display to turn off.
    logs=ROOT/'logs'; logs.mkdir(exist_ok=True)
    log_path=logs/('full_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.log')
    print(f'Log: {log_path}',flush=True)
    print('Ctrl+C zatrzymuje obliczenia. Ponowny dwuklik wznowi prace.',flush=True)
    print('Automatyczne uspienie jest wstrzymane na czas pracy; ekran moze sie wylaczyc.',flush=True)
    child=None
    try:
        with log_path.open('w',encoding='utf8',buffering=1) as log:
            for arguments in [
                ['resume','--resume-mode','full','--workers','6','--stage','all'],
                ['report'],
            ]:
                command=[sys.executable,'-u',str(ROOT/'experiment.py'),*arguments]
                log.write('\nCOMMAND '+subprocess.list2cmdline(command)+'\n')
                env=dict(os.environ,PYTHONIOENCODING='utf-8',PYTHONUNBUFFERED='1')
                child=subprocess.Popen(command,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace')
                for line in child.stdout:
                    print(line,end='',flush=True); log.write(line)
                code=child.wait(); child=None
                if code: raise RuntimeError(f'Etap {arguments[0]} zakonczyl sie kodem {code}; zobacz {log_path}')
        report=ROOT/c['output_dir']/run_hash[:12]/'report/report.html'
        print(f'CALY EKSPERYMENT I RAPORT ZAKONCZONE. Raport: {report}',flush=True)
    except KeyboardInterrupt:
        print('\nZatrzymuje procesy tego uruchomienia...',flush=True)
        if child is not None and child.poll() is None:
            if os.name=='nt': subprocess.run(['taskkill','/PID',str(child.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            else: child.terminate()
            child.wait(timeout=30)
        print('Zatrzymano. Kompletne wyniki pozostaly zapisane. Ponowny dwuklik wznowi prace.',flush=True)
    finally:
        if kernel:
            kernel.SetThreadExecutionState(0x80000000)
            if mutex:
                kernel.CloseHandle.argtypes=[wintypes.HANDLE]; kernel.CloseHandle(mutex)

if __name__=='__main__':
    try: main()
    except Exception as error:
        print(f'BLAD: {error}',file=sys.stderr,flush=True); sys.exit(1)
