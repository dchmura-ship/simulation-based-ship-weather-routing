from common import ROOT,read,atomic,sha
from model import coordinates
from pathlib import Path
import zipfile,pandas as pd,numpy as np
c=read(ROOT/'config.json');cases=read(ROOT/'prepared/design_cases.json');audit=[]
prior_path=ROOT/'audit/design_ais.json';prior={x['case_id']:x for x in read(prior_path)} if prior_path.exists() else {}
for case in cases:
 out=ROOT/'prepared'/('design_'+case['case_id']+'_ais.csv')
 if not out.exists():
  archive=Path(c['data']['ais_dir'])/('aisdk-'+case['start_utc'][:10]+'.zip');parts=[];rows=0
  print('Reading design AIS',archive.name,case['mmsi'],flush=True)
  with zipfile.ZipFile(archive) as z:
   for name in z.namelist():
    if not name.endswith('.csv'):continue
    with z.open(name) as f:
     for chunk in pd.read_csv(f,usecols=['# Timestamp','MMSI','Latitude','Longitude','SOG','COG','Heading'],chunksize=250000):
      rows+=len(chunk);g=chunk[chunk.MMSI==case['mmsi']].copy()
      if len(g):
       g['epoch']=pd.to_datetime(g['# Timestamp'],format='%d/%m/%Y %H:%M:%S',utc=True).astype('datetime64[ns, UTC]').astype('int64')/1e9
       g=g[g.epoch.between(case['epoch'],case['epoch']+case['duration_s'])]
       if len(g):parts.append(g)
      if rows%2500000==0:print('Rows',rows,flush=True)
  if not parts:raise RuntimeError('No original AIS for design case')
  d=pd.concat(parts).drop_duplicates(['epoch','Latitude','Longitude']).sort_values('epoch');d.to_csv(out,index=False)
 else:d=pd.read_csv(out)
 conflicts=d.duplicated('epoch',keep=False);nconf=max(int(conflicts.sum()),prior.get(case['case_id'],{}).get('conflicting_timestamp_rows_removed',0));d=d.loc[~conflicts].copy();d.to_csv(out,index=False)
 scale,_=coordinates(case);ll=d[['Longitude','Latitude']].to_numpy();t=d.epoch.to_numpy();gap=np.diff(t);v=np.linalg.norm(np.diff(ll,axis=0)*scale,axis=1)/gap
 assert len(d)>=60 and gap.min()>0 and gap.max()<=600 and v.max()<=18
 assert d.SOG.between(3,30).all() and d.COG.between(0,360,inclusive='left').all()
 assert np.linalg.norm((ll[0]-case['start'])*scale)<1 and np.linalg.norm((ll[-1]-case['target'])*scale)<1
 audit.append(dict(case_id=case['case_id'],points=len(d),conflicting_timestamp_rows_removed=nconf,max_gap_s=float(gap.max()),max_position_speed_m_s=float(v.max()),sha256=sha(out),passed=True))
atomic(ROOT/'audit/design_ais.json',audit);print(audit,flush=True)
