import zipfile,time,json,os
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from pyproj import Geod
from common import ROOT,atomic_json,digest
from environment import Environment

COLS=['# Timestamp','Type of mobile','MMSI','Latitude','Longitude','SOG','COG','Heading','Ship type','Length']
def prepare(c):
    start=time.perf_counter(); cfg=c['ais']; cache=ROOT/'cache/ais'; cache.mkdir(parents=True,exist_ok=True)
    archives=sorted((Path(c['source_root'])/'AIS DANISH DK').glob('aisdk-2026-02-0[1-7].zip'))
    logs=[]; parts=[]; sources=[]
    for i,p in enumerate(archives):
        source={'path':str(p),'size':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns}; sources.append(source)
        key=digest({'source':source,'filters':cfg,'cache_schema':2}); dest=cache/f'{p.stem}_{key[:12]}.csv.gz'; log=dest.with_suffix('.json')
        if dest.exists() and log.exists(): logs.append(json.loads(log.read_text())); parts.append(dest); continue
        count=Counter(); rows=[]; lo,hi,la,lb=cfg['bbox']
        with zipfile.ZipFile(p) as z:
            name=next(n for n in z.namelist() if n.lower().endswith('.csv'))
            with z.open(name) as stream:
                for chunk in pd.read_csv(stream,usecols=COLS,chunksize=cfg['chunksize'],low_memory=False):
                    count['raw']+=len(chunk)
                    for k in ['Latitude','Longitude','SOG','COG','Heading','Length','MMSI']: chunk[k]=pd.to_numeric(chunk[k],errors='coerce')
                    valid=chunk.Latitude.between(-90,90)&chunk.Longitude.between(-180,180)
                    count['invalid_position']+=int((~valid).sum()); chunk=chunk[valid]
                    area=chunk.Longitude.between(lo,hi)&chunk.Latitude.between(la,lb)
                    count['outside_bbox']+=int((~area).sum()); chunk=chunk[area].copy()
                    cls=chunk['Type of mobile'].eq('Class A')&chunk.MMSI.between(100000000,999999999)
                    count['not_class_A_or_invalid_mmsi']+=int((~cls).sum()); chunk=chunk[cls].copy()
                    t=pd.to_datetime(chunk['# Timestamp'],format=cfg['time_format'],errors='coerce',utc=True)
                    valid=t.notna()&(t>=pd.Timestamp(cfg['start']))&(t<pd.Timestamp(cfg['end']))
                    count['invalid_or_outside_time']+=int((~valid).sum()); chunk=chunk[valid].copy(); t=t[valid]
                    chunk['utc_s']=t.dt.as_unit('ns').astype('int64')//10**9
                    if len(chunk) and not chunk.utc_s.between(1700000000,2000000000).all(): raise ValueError('Unexpected timestamp epoch or unit')
                    # Invalid/stopped points stay in cache as hard segment boundaries.
                    chunk['valid_motion']=chunk.SOG.between(cfg['min_sog_kn'],cfg['max_sog_kn'])&chunk.COG.ge(0)&chunk.COG.lt(360)
                    count['invalid_or_stopped_motion']+=int((~chunk.valid_motion).sum())
                    count['cached']+=len(chunk); rows.append(chunk.drop(columns=['# Timestamp','Type of mobile']))
                    if count['raw']%2000000==0: print(f'AIS {i+1}/{len(archives)} rows={count["raw"]:,} cached={count["cached"]:,} elapsed={time.perf_counter()-start:.0f}s ETA=not yet available',flush=True)
        df=pd.concat(rows,ignore_index=True); tmp=dest.with_suffix('.tmp'); df.to_csv(tmp,index=False,compression='gzip'); os.replace(tmp,dest)
        record={'archive':p.name,'counts':dict(count),'cache':str(dest),'key':key}; atomic_json(log,record); logs.append(record); parts.append(dest)
        print(f'AIS archive complete {i+1}/{len(archives)} ({100*(i+1)/len(archives):.1f}%) elapsed={time.perf_counter()-start:.1f}s',flush=True)
    atomic_json(ROOT/'audit/ais_filter_counts.json',logs)
    df=pd.concat([pd.read_csv(p) for p in parts],ignore_index=True).sort_values(['MMSI','utc_s'])
    count=Counter(); count['cached_total']=len(df)
    # Conflicting same-second positions are excluded, exact duplicates counted separately.
    before=len(df); df=df.drop_duplicates(['MMSI','utc_s','Latitude','Longitude']); count['exact_position_time_duplicates']=before-len(df)
    conflict=df.duplicated(['MMSI','utc_s'],keep=False); count['conflicting_timestamp_rows']=int(conflict.sum()); df.loc[conflict,'valid_motion']=False
    df=df.drop_duplicates(['MMSI','utc_s'],keep='first')
    env=Environment(); geod=Geod(ellps='WGS84'); cases=[]; tracks={}; rejected=[]
    for mmsi,ship in df.groupby('MMSI',sort=True):
        ship=ship.sort_values('utc_s').copy(); dt=ship.utc_s.diff().to_numpy()
        _,_,dist=geod.inv(ship.Longitude.to_numpy()[:-1],ship.Latitude.to_numpy()[:-1],ship.Longitude.to_numpy()[1:],ship.Latitude.to_numpy()[1:])
        jumps=np.r_[False,dist/np.maximum(dt[1:],1)>cfg['max_implied_speed_ms']]
        gaps=dt>cfg['max_gap_s']; valid=ship.valid_motion.to_numpy(dtype=bool)
        boundary=(~valid)|np.r_[True,~valid[:-1]]|jumps|gaps
        count['long_gaps']+=int(gaps.sum()); count['position_jumps']+=int(jumps.sum())
        ship['segment']=np.cumsum(boundary)
        for sid,seg in ship[valid].groupby('segment'):
            if len(seg)<cfg['min_points'] or seg.utc_s.iloc[-1]-seg.utc_s.iloc[0]<cfg['duration_s']:
                count['short_segments']+=1; continue
            t0=int(seg.utc_s.iloc[0]); end=int(seg.utc_s.iloc[-1]); ts=seg.utc_s.to_numpy()
            while t0+cfg['duration_s']<=end:
                t1=t0+cfg['duration_s']; cid=f'{int(mmsi)}_{t0}'; sample_t=np.arange(t0,t1+c['simulation']['dt_s'],c['simulation']['dt_s'])
                lon=np.interp(sample_t,ts,seg.Longitude); lat=np.interp(sample_t,ts,seg.Latitude)
                _,_,distance=geod.inv(lon[0],lat[0],lon[-1],lat[-1])
                reason=None
                if not cfg['min_distance_m']<=distance<=cfg['max_distance_m']: reason='distance_outside_model_range'
                vals=env.sample(sample_t,lon,lat)
                if np.any(vals['outside']): reason='outside_environment_domain'
                elif np.any(vals['land_mask_proxy']): reason='persistent_missing_mask'
                elif np.any(vals['missing']): reason='missing_environment'
                if reason:
                    count[reason]+=1; rejected.append({'case_id':cid,'mmsi':int(mmsi),'reason':reason})
                else:
                    sog=float(np.interp(t0,ts,seg.SOG)); cog=float(np.rad2deg(np.interp(t0,ts,np.unwrap(np.deg2rad(seg.COG))))%360)
                    heading=float(seg.Heading.iloc[np.searchsorted(ts,t0)])
                    if not 0<=heading<360: heading=None
                    case={'case_id':cid,'mmsi':int(mmsi),'start_utc_s':t0,'horizon_s':cfg['duration_s'],'lon':float(lon[0]),'lat':float(lat[0]),'goal_lon':float(lon[-1]),'goal_lat':float(lat[-1]),'sog_ms':sog*1852/3600,'cog_deg':cog,'heading_deg_observed':heading,'distance_m':float(distance),'mean_wave_m':float(np.mean(vals['VHM0'])),'mean_current_ms':float(np.mean(np.hypot(vals['uo'],vals['vo']))),'mean_wind_ms':float(np.mean(np.hypot(vals['u10'],vals['v10']))),'source_segment':int(sid)}
                    cases.append(case)
                    raw=seg[seg.utc_s.between(t0,t1)]
                    tracks[cid]={'utc_s':sample_t.tolist(),'lon':lon.tolist(),'lat':lat.tolist(),'raw_utc_s':raw.utc_s.tolist(),'raw_lon':raw.Longitude.tolist(),'raw_lat':raw.Latitude.tolist()}
                t0=t1
    candidates=pd.DataFrame(cases); candidates.to_csv(ROOT/'audit/ais_candidates.csv',index=False)
    selected=[]; used=Counter()
    if cases:
        candidates['stratum']=pd.qcut(candidates.mean_wave_m,3,labels=False,duplicates='drop').fillna(0).astype(int)
        groups=[g.sort_values('case_id').to_dict('records') for _,g in candidates.groupby('stratum')]
        while any(groups) and len(selected)<cfg['max_cases']:
            for group in groups:
                while group:
                    case=group.pop(0)
                    if used[case['mmsi']]<cfg['max_cases_per_ship']:
                        selected.append(case); used[case['mmsi']]+=1; break
                if len(selected)>=cfg['max_cases']: break
    manifest={'config_data_hash':digest({'ais':cfg,'simulation':c['simulation'],'sources':sources,'environment':env.meta['hash']}),'sources':sources,'cases':selected,'selection':'deterministic round-robin wave tertiles; at most two nonoverlapping segments per ship','timezone_status':'UTC assumption consistent with AIS convention; no timezone field in source CSV','preparation_seconds':time.perf_counter()-start}
    manifest['hash']=digest(manifest)
    atomic_json(ROOT/'data/manifest.json',manifest); atomic_json(ROOT/'data/tracks.json',{x['case_id']:tracks[x['case_id']] for x in selected})
    atomic_json(ROOT/'audit/ais_segment_counts.json',dict(count)); atomic_json(ROOT/'audit/rejected_cases.json',rejected)
    pd.DataFrame(selected).to_csv(ROOT/'data/cases.csv',index=False)
    print(f'Frozen {len(selected)} cases / {len(used)} ships; candidates={len(cases)}; elapsed={time.perf_counter()-start:.1f}s',flush=True)
    if not selected: raise RuntimeError('No AIS cases survive. See audit rejection counts; optimization prohibited.')
    return manifest
