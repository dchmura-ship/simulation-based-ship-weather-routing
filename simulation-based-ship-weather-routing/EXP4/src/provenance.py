import hashlib,json,time
from pathlib import Path
from common import ROOT,atomic_json,config
def main():
    c=config(); base=Path(c['source_root']); files=sorted((base/'AIS DANISH DK').glob('*.zip'))+sorted((base/'Dane ERA5 CEMES').rglob('*.nc'))
    rows=[]; started=time.perf_counter()
    for p in files:
        with p.open('rb') as f: sha=hashlib.file_digest(f,'sha256').hexdigest()
        rows.append({'path':str(p),'bytes':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns,'sha256':sha})
    atomic_json(ROOT/'audit/input_sha256.json',{'files':rows,'seconds':time.perf_counter()-started})
    old=base/'2 publikacja/4 eksperyment/3 wersja wrzucona do pracy'; copied=[]
    for p in (ROOT/'legacy').rglob('*'):
        if not p.is_file() or '__pycache__' in p.parts: continue
        source=old/p.relative_to(ROOT/'legacy')
        if source.exists():
            with p.open('rb') as f: a=hashlib.file_digest(f,'sha256').hexdigest()
            with source.open('rb') as f: b=hashlib.file_digest(f,'sha256').hexdigest()
            copied.append({'path':str(source),'copy':str(p),'identical':a==b,'sha256':a})
    assert all(r['identical'] for r in copied)
    atomic_json(ROOT/'audit/legacy_copy_verification.json',copied)
    print(f'Hashed {len(rows)} input files; verified {len(copied)} legacy copies')
if __name__=='__main__': main()
