"""Read-only source/data audit and requalification of the pre-existing cohort."""
import json,zipfile,shutil,copy
from pathlib import Path
import numpy as np
import pandas as pd
import xarray as xr
from common import ROOT,atomic,sha,read
from environment import Environment
from model import coordinates

def run(config):
    out=ROOT/'audit';out.mkdir(exist_ok=True);prepared=ROOT/'prepared';prepared.mkdir(exist_ok=True)
    info={}
    for kind in ['currents','waves','wind']:
        path=Path(config['data'][kind]);item={'path':str(path),'sha256':sha(path),'bytes':path.stat().st_size,'coordinates':{},'variables':{}}
        with xr.open_dataset(path,engine='h5netcdf') as ds:
            item['attributes']=dict(ds.attrs)
            for k,a in ds.coords.items():
                v=a.values; entry={'dims':list(a.dims),'count':v.size,'attributes':dict(a.attrs),'encoding':{k:str(v) for k,v in a.encoding.items() if k in ['units','calendar','_FillValue']}}
                if v.size<=2:entry['values']=[str(x) for x in np.asarray(v).reshape(-1)]
                if v.ndim==1 and v.size>1 and v.dtype.kind=='M':entry['increments_s']=np.unique(np.diff(v)/np.timedelta64(1,'s')).tolist()
                if v.size>1 and v.ndim==1:
                    entry.update(min=str(min(v)),max=str(max(v)),unique=int(len(np.unique(v))))
                    if v.dtype.kind in 'fiuM':entry['ascending']=bool(np.all(np.diff(v)>np.timedelta64(0,'ns'))) if v.dtype.kind=='M' else bool(np.all(np.diff(v)>0));entry['descending']=bool(np.all(np.diff(v)<0)) if v.dtype.kind!='M' else False
                item['coordinates'][k]=entry
            for k,a in ds.data_vars.items():
                v=a.values
                item['variables'][k]={'dims':list(a.dims),'attributes':dict(a.attrs),'fill_value':str(a.encoding.get('_FillValue')),'missing':int((~np.isfinite(v)).sum()),'total':int(v.size),'min':float(np.nanmin(v)),'max':float(np.nanmax(v)),'persistent_missing_cells':int(np.all(~np.isfinite(v),axis=0).sum())}
            tn='time' if 'time' in ds.coords else 'valid_time'
            if len(np.unique(ds[tn].values))!=ds[tn].size:raise ValueError('duplicate time')
            if ds[tn].encoding.get('calendar','standard') not in ['standard','proleptic_gregorian','gregorian']:raise ValueError('unsupported calendar')
            expected={'uo':'m s-1','vo':'m s-1','VHM0':'m','VMDR':'degree','VTM10':'s','u10':'m s**-1','v10':'m s**-1'}
            for k,a in ds.data_vars.items():
                unit=a.attrs.get('units','').replace(' ','').replace('**','^')
                if k in ['uo','vo','u10','v10'] and unit not in ['ms-1','ms^-1','m/s']:raise ValueError('velocity units '+unit)
                if k in ['VHM0','VTM10'] and a.attrs.get('units')!=expected[k]:raise ValueError('wave units')
                if k=='VMDR' and unit not in ['degree','degrees','degrees_true']:raise ValueError('direction units')
        info[kind]=item
    atomic(out/'environment.json',info)
    env=Environment(config);source=Path(config['data']['exp2_prepared']);manifest=read(source/'manifest.json')
    logs=[];accepted=[]
    for original in manifest['cases']:
        c=copy.deepcopy(original); p=source/c['ais_track_file']; reason=[]
        if sha(p)!=c['ais_track_sha256']:raise ValueError('Existing AIS track checksum mismatch')
        df=pd.read_csv(p); t=pd.to_datetime(df['# Timestamp'],format='%d/%m/%Y %H:%M:%S',utc=True).astype('datetime64[ns, UTC]').astype('int64').to_numpy()/1e9
        ll=df[['Longitude','Latitude']].to_numpy();scale,target=coordinates(c);gap=np.diff(t);speed=np.linalg.norm(np.diff(ll,axis=0)*scale,axis=1)/np.maximum(gap,1e-12)
        sel=config['selection']
        if len(df)<sel['min_points'] or np.any(gap<=0) or gap.max()>sel['max_gap_s']:reason.append('time_continuity')
        if not np.isfinite(ll).all() or np.any(speed>sel['max_position_speed_m_s']):reason.append('positions')
        if not df.SOG.between(sel['min_sog_knots'],sel['max_sog_knots']).all() or not df.COG.between(0,360,inclusive='left').all():reason.append('sog_cog')
        if df.MMSI.nunique()!=1 or int(df.MMSI.iloc[0])!=c['mmsi']:reason.append('mmsi')
        if np.linalg.norm(target)<sel['min_length_m']:reason.append('length')
        if c['horizon_s']>config['simulation']['max_horizon_s']:reason.append('horizon')
        # Rotated 6 km corridor, as in Exp2; axes-aligned bounds of its four corners.
        normal=np.array([-target[1],target[0]])/np.linalg.norm(target)
        corners=np.array([normal*6000,-normal*6000,target+normal*6000,target-normal*6000])/scale+c['start']
        for key,g in env.fields.items():
            bounds=[(c['epoch'],c['epoch']+c['horizon_s']),(corners[:,1].min(),corners[:,1].max()),(corners[:,0].min(),corners[:,0].max())]
            slices=[]
            for a,(lo,hi) in zip(g.axes,bounds):
                if lo<a[0] or hi>a[-1]:reason.append('coverage_'+key);break
                slices.append(slice(max(0,np.searchsorted(a,lo)-1),min(len(a),np.searchsorted(a,hi)+1)))
            if len(slices)==3 and not np.isfinite(g.values[tuple(slices)]).all():reason.append('missing_corridor_'+key)
        values,err=env.sample(np.array([c['epoch']]),np.array([c['start'][0]]),np.array([c['start'][1]]))
        if err[0]!='ok': reason.append(err[0])
        else:
            first=df.iloc[0];cog=np.deg2rad(first.COG);water=first.SOG*1852/3600*np.array([np.sin(cog),np.cos(cog)])-values[0,1:3]
            heading=float(np.rad2deg(np.arctan2(water[0],water[1]))%360); reported=float(first.Heading)
            if 0<=reported<360 and abs((reported-heading+180)%360-180)<=45: heading=reported
            c['initial_state']={'speed_through_water_m_s':float(np.linalg.norm(water)),'heading_used_deg':heading,'sog_knots':float(first.SOG),'cog_deg':float(first.COG),'heading_validated':False}
        logs.append({'case_id':c['case_id'],'status':'excluded' if reason else 'accepted','reasons':sorted(set(reason)),'source_sha256':sha(p),'points':len(df),'max_gap_s':float(gap.max())})
        if not reason:
            c.pop('environment_series',None);c.pop('coverage',None);c['departure_date_utc']=c['start_utc'][:10]
            shutil.copy2(p,prepared/p.name);accepted.append(c)
    atomic(prepared/'cases.json',accepted);atomic(out/'cohort_requalification.json',logs)
    # Design routes are specified in advance and excluded from the test cohort.
    eligible=read(source/'eligible_cohort.json');pilot=[]
    for mmsi in config['selection']['pilot_mmsi']:
        match=[c for c in eligible if c['mmsi']==mmsi]
        if match:
            c=copy.deepcopy(sorted(match,key=lambda c:c['case_id'])[0]);c['departure_date_utc']=c['start_utc'][:10];c.pop('environment_series',None);c.pop('coverage',None);pilot.append(c)
    atomic(prepared/'design_cases.json',pilot[:config['pilot']['case_count']])
    archives=[]
    for p in sorted(Path(config['data']['ais_dir']).glob('*.zip')):
        with zipfile.ZipFile(p) as z:members=[{'name':i.filename,'bytes':i.file_size,'crc':i.CRC} for i in z.infolist()]
        archives.append({'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p),'members':members})
    atomic(out/'ais_archives.json',archives)
    atomic(out/'summary.json',{'accepted':len(accepted),'excluded':len(logs)-len(accepted),'pilot':len(pilot[:config['pilot']['case_count']]),'independent_land_mask':False,'bathymetry':False,'ais_scope':'Revalidated all rows of preserved tracks; raw archives hashed, not fully reselected. UTC assumed from DMA export convention, timestamps naive.'})
    print('Audit:',len(accepted),'accepted,',len(logs)-len(accepted),'excluded; design:',len(pilot[:config['pilot']['case_count']]),flush=True)
    return info
