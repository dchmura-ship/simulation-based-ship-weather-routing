import os
import json, zipfile, csv, io, hashlib, ast
from pathlib import Path
import netCDF4 as nc
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent
BASE=Path(os.environ.get('SIMPAT_DATA_ROOT', str(Path(__file__).resolve().parent/'data/external')))
OLD=BASE/'2 publikacja/4 eksperyment/3 wersja wrzucona do pracy'
def main():
    out=ROOT/'audit'; out.mkdir(exist_ok=True)
    metadata=[]
    for p in (BASE/'Dane ERA5 CEMES').rglob('*.nc'):
        with nc.Dataset(p) as ds:
            row={'path':str(p),'bytes':p.stat().st_size,'attrs':{k:ds.getncattr(k) for k in ds.ncattrs()},'coords':{},'variables':{}}
            for k,v in ds.variables.items():
                attrs={a:v.getncattr(a) for a in v.ncattrs()}
                if k in ds.dimensions:
                    a=np.asarray(v[:])
                    if k in ['time','valid_time']:
                        dates=nc.num2date(a,v.units,only_use_cftime_datetimes=False)
                        a=np.array([str(t) for t in dates]); attrs['timezone']='UTC'
                    row['coords'][k]={'shape':list(a.shape),'first':str(a.flat[0]),'last':str(a.flat[-1]),'min':str(min(a.flat)),'max':str(max(a.flat)),'attrs':attrs}
                    if k in ['time','valid_time']: row['coords'][k]['steps_seconds']=np.unique(np.diff(dates).astype('timedelta64[s]').astype(int)).tolist()
                else:
                    index=tuple(slice(None) if d in ['latitude','longitude','lat','lon'] else 0 for d in v.dimensions)
                    try: a=np.ma.filled(np.ma.asarray(v[index],dtype=float),np.nan)
                    except (ValueError,TypeError): a=np.array([np.nan])
                    row['variables'][k]={'dims':list(v.dimensions),'shape':list(v.shape),'attrs':attrs,'encoding_fill':str(attrs.get('_FillValue')),'first_slice_nan_fraction':float(np.mean(~np.isfinite(a)))}
            metadata.append(row)
    (out/'netcdf_metadata.json').write_text(json.dumps(metadata,indent=2,default=str),encoding='utf8')
    headers=[]
    for p in sorted((BASE/'AIS DANISH DK').glob('*.zip')):
        with zipfile.ZipFile(p) as z:
            for n in z.namelist():
                if not n.lower().endswith('.csv'): continue
                with z.open(n) as f:
                    r=csv.reader(io.TextIOWrapper(f,encoding='utf-8-sig'))
                    headers.append({'archive':str(p),'member':n,'uncompressed_bytes':z.getinfo(n).file_size,'header':next(r),'sample':[next(r) for _ in range(3)]})
    (out/'ais_headers.json').write_text(json.dumps(headers,indent=2),encoding='utf8')
    inventory=[]
    for p in OLD.rglob('*'):
        if not p.is_file(): continue
        row={'path':str(p),'bytes':p.stat().st_size,'sha256':hashlib.file_digest(p.open('rb'),'sha256').hexdigest()}
        if p.suffix=='.csv':
            df=pd.read_csv(p); row.update(rows=len(df),columns=list(df.columns))
            if 'algorithm' in df: row['algorithms']=df.algorithm.unique().tolist()
        if p.suffix=='.json': row['content']=json.loads(p.read_text())
        inventory.append(row)
    (out/'legacy_inventory.json').write_text(json.dumps(inventory,indent=2,default=str),encoding='utf8')
    source=(ROOT/'legacy/moeda_benchmark_fixed.py').read_text(encoding='utf8')
    tree=ast.parse(source)
    functions=[{'name':n.name,'line':n.lineno,'end':n.end_lineno} for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.ClassDef))]
    (out/'legacy_functions.json').write_text(json.dumps(functions,indent=2),encoding='utf8')
    print(json.dumps(metadata,indent=2,default=str))
    print('AIS first sample:',headers[0])
if __name__=='__main__': main()
