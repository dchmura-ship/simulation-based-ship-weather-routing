import os
import json, hashlib, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import xarray as xr

BASE = Path(os.environ.get('SIMPAT_ENV_DIR', str(Path(__file__).resolve().parent/'data/external/environment')))
AIS = Path(os.environ.get('SIMPAT_AIS_DIR', str(Path(__file__).resolve().parent/'data/external/ais')))
OUT = Path(__file__).resolve().parent
FILES = {'waves': BASE/'cmems_mod_bal_wav_anfc_PT1H-i_1776258766392.nc', 'currents': BASE/'cmems_mod_bal_phy_anfc_PT1H-i_1776255685064.nc'}

def main():
    report = {}
    for name, path in FILES.items():
        ds = xr.open_dataset(path)
        r = {'path': str(path), 'attrs': dict(ds.attrs), 'coordinates': {}, 'variables': {}}
        for c in ds.coords:
            a = ds[c].values
            r['coordinates'][c] = {'size': a.size, 'min': str(a.min()), 'max': str(a.max()), 'attrs': dict(ds[c].attrs), 'encoding_units': ds[c].encoding.get('units'), 'unique_differences': [str(x) for x in np.unique(np.diff(a.reshape(-1)))] if a.size>1 else [], 'values': a.tolist() if c=='depth' else None}
        for v in (['VHM0'] if name=='waves' else ['uo','vo']):
            a = ds[v]
            r['variables'][v] = {'dims': a.dims, 'shape': a.shape, 'attrs': dict(a.attrs), 'missing': int(a.isnull().sum()), 'total': a.size, 'min': float(a.min()), 'max': float(a.max()), 'fill_value': str(a.encoding.get('_FillValue'))}
        r['old_points'] = {}
        for label, lon, lat in [('start',18.65,54.35),('target',20.5,55.5)]:
            inside = bool(ds.longitude.min()<=lon<=ds.longitude.max() and ds.latitude.min()<=lat<=ds.latitude.max())
            r['old_points'][label] = {'inside_bbox': inside, 'nearest_cell_valid_fraction': {v: float(ds[v].sel(longitude=lon,latitude=lat,method='nearest').notnull().mean()) for v in r['variables']}} if inside else {'inside_bbox':False}
        report[name]=r
        print(name, json.dumps(r,default=str), flush=True)
    report['ais_archives']=[]
    for p in sorted(AIS.glob('*.zip')):
        with zipfile.ZipFile(p) as z:
            members=[n for n in z.namelist() if n.lower().endswith('.csv')]
            with z.open(members[0]) as f:
                sample=pd.read_csv(f,nrows=3)
            report['ais_archives'].append({'path':str(p),'members':members,'columns':sample.columns.tolist(),'sample':sample.to_dict('records')})
    (OUT/'audit.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf-8')

if __name__=='__main__': main()
