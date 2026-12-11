"""Standard-library-only checks. Never imports experimental modules."""
import ast,csv,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def validate():
    errors=[]; counts={'python':0,'json':0,'csv':0,'checksums':0}
    for p in ROOT.rglob('*'):
        if not p.is_file() or any(x in p.parts for x in ['__pycache__','.venv','work','.git']):continue
        rel=p.relative_to(ROOT).as_posix()
        try:
            if p.suffix=='.py':ast.parse(p.read_text(encoding='utf-8-sig'),filename=rel);counts['python']+=1
            if p.suffix=='.json':json.loads(p.read_text(encoding='utf-8-sig'));counts['json']+=1
            if p.suffix=='.csv':
                with p.open(encoding='utf-8-sig',newline='') as f:
                    reader=csv.reader(f);header=next(reader)
                    for n,row in enumerate(reader,2):
                        if len(row)!=len(header):raise ValueError(f'CSV width mismatch at row {n}')
                counts['csv']+=1
        except Exception as e:errors.append({'file':rel,'error':str(e)})
    manifest=ROOT/'REPOSITORY_MANIFEST.csv'
    if manifest.exists():
        seen=set()
        with manifest.open(encoding='utf8',newline='') as f:
            for row in csv.DictReader(f):
                p=ROOT/row['path'];counts['checksums']+=1
                if row['path'] in seen:errors.append({'file':row['path'],'error':'Duplicate manifest entry'})
                seen.add(row['path'])
                if not p.resolve().is_relative_to(ROOT.resolve()):errors.append({'file':row['path'],'error':'Manifest path outside repository'});continue
                if not p.is_file():errors.append({'file':row['path'],'error':'Missing payload'})
                elif hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:errors.append({'file':row['path'],'error':'Checksum mismatch'})
                elif p.stat().st_size!=int(row['bytes']):errors.append({'file':row['path'],'error':'Size mismatch'})
    else:errors.append({'file':'REPOSITORY_MANIFEST.csv','error':'Missing manifest'})
    sums=ROOT/'SHA256SUMS.txt'
    if sums.exists():
        for line in sums.read_text(encoding='utf8').splitlines():
            expected,name=line.split('  ',1);p=ROOT/name
            if not p.resolve().is_relative_to(ROOT.resolve()):errors.append({'file':name,'error':'Checksum path outside repository'});continue
            if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=expected:errors.append({'file':name,'error':'SHA256SUMS mismatch'})
    else:errors.append({'file':'SHA256SUMS.txt','error':'Missing checksum list'})
    experiments=[exp for exp in ['EXP1','EXP2','EXP3','EXP4'] if (ROOT/exp).is_dir()]
    if not experiments:errors.append({'file':'.','error':'No experiment directory'})
    for exp in experiments:
        for folder in ['src','configs','cases','analysis','visualization','results_summary','tests']:
            if not (ROOT/exp/folder).is_dir():errors.append({'file':exp+'/'+folder,'error':'Missing required directory'})
    if 'EXP4' in experiments:
        c=json.loads((ROOT/'EXP4/src/config.json').read_text())
        if c['optimization']['dimensions']!=[20,40,80,120,160]:errors.append({'file':'EXP4/src/config.json','error':'Unexpected dimension design'})
    report={'scope':'Static packaging validation; NOT full computational reproduction','counts':counts,'errors':errors,'passed':not errors}
    print(json.dumps(report,indent=2));return 1 if errors else 0
if __name__=='__main__':sys.exit(validate())
