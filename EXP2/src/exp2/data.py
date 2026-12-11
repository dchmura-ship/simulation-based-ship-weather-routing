"""AIS-only selection before optimization; corridor validation against full environmental horizon."""
import time
import zipfile
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from .common import Frame,write_json,sha256,fingerprint
from .environment import Environment,CoverageError

COLS=['# Timestamp','MMSI','Latitude','Longitude','SOG','COG','Heading','Ship type','Length','Navigational status']

def scan(config,out,env,reuse=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);parts=[];inventory=[]
    files=sorted(Path(config['ais_dir']).glob('*.zip'))
    if not files:raise FileNotFoundError('No Danish AIS ZIP archives in '+config['ais_dir'])
    if reuse:
        streams=[(str(reuse),pd.read_csv(reuse,usecols=COLS,chunksize=250000,low_memory=False))]
    else:streams=[]
    def process(reader,name):
        stats=dict(source=name,rows=0,inside_bbox_time=0,invalid_timestamp=0,min_utc=None,max_utc=None)
        for chunk in reader:
            ts=pd.to_datetime(chunk['# Timestamp'],format='%d/%m/%Y %H:%M:%S',errors='coerce',utc=True)
            stats['rows']+=len(chunk);stats['invalid_timestamp']+=int(ts.isna().sum())
            if ts.notna().any():
                a=ts.min().isoformat();b=ts.max().isoformat();stats['min_utc']=min(stats['min_utc'] or a,a);stats['max_utc']=max(stats['max_utc'] or b,b)
            for col in ['MMSI','Latitude','Longitude','SOG','COG','Heading','Length']:chunk[col]=pd.to_numeric(chunk[col],errors='coerce')
            ok=chunk.Longitude.between(*[env.lo[0],env.hi[0]])&chunk.Latitude.between(env.lo[1],env.hi[1])&ts.between(pd.Timestamp(env.t0,unit='s',tz='UTC'),pd.Timestamp(env.t1,unit='s',tz='UTC'))
            stats['inside_bbox_time']+=int(ok.sum())
            # Retain only vessel types of interest; motion filtering later must split segments.
            ok &= chunk['Ship type'].isin(config['selection']['ship_types'])
            if ok.any():
                part=chunk.loc[ok].copy();part['epoch']=ts[ok].astype('datetime64[ns, UTC]').astype('int64')/1e9;parts.append(part)
        return stats
    if reuse:
        for name,reader in streams:inventory.append(process(reader,name))
        cache=dict(path=str(Path(reuse).resolve()),sha256=sha256(reuse),scope='Reuse of previously filtered Danish AIS; not a fresh full raw scan')
    else:
        cache=None
        for p in files:
            print('AIS scan:',p.name,flush=True)
            with zipfile.ZipFile(p) as z:
                for member in z.namelist():
                    if member.lower().endswith('.csv'):
                        with z.open(member) as f:inventory.append(process(pd.read_csv(f,usecols=COLS,chunksize=250000,low_memory=False),p.name+'::'+member))
            write_json(out/'scan_progress.json',inventory)
    if not parts:raise ValueError('No AIS rows in common environment domain')
    d=pd.concat(parts,ignore_index=True)
    d=d.drop_duplicates(['MMSI','epoch','Longitude','Latitude']).sort_values(['MMSI','epoch'])
    conflicts=d.duplicated(['MMSI','epoch'],keep=False);nconf=int(conflicts.sum());d=d[~conflicts]
    write_json(out/'ais_audit.json',dict(sources=inventory,reused_cache=cache,archive_inventory=[dict(path=str(p),bytes=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns) for p in files],retained_rows=len(d),conflicting_rows_removed=nconf,timezone=config['ais_timezone'],timezone_basis=config['ais_timezone_basis']))
    return d

def prepare(config,out,reuse=None):
    started=time.perf_counter();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    env=Environment(config);write_json(out/'environment_audit.json',env.metadata)
    d=scan(config,out,env,reuse);sel=config['selection'];proposals=[];rejections=Counter()
    # Vessel types identify trajectories; every case uses the SAME reference ship, not its real engine.
    for mmsi,g in d.groupby('MMSI',sort=True):
        if not np.isfinite(mmsi) or not 100000000<=mmsi<=999999999:continue
        g=g.sort_values('epoch').copy()
        moving=g.SOG.between(sel['min_sog_knots'],sel['max_sog_knots'])&~g['Navigational status'].isin(['Moored','At anchor','Aground'])
        coords=g[['Longitude','Latitude']].to_numpy()
        scl=np.array([111195*np.cos(np.deg2rad(g.Latitude.mean())),111195])
        delta=np.r_[0,np.linalg.norm(np.diff(coords*scl,axis=0),axis=1)];gap=g.epoch.diff().fillna(0).to_numpy()
        cut=(gap>sel['max_gap_s'])|(gap<=0)|(delta/np.maximum(gap,1)>sel['max_position_speed_m_s'])|~moving.to_numpy()|~moving.shift(fill_value=False).to_numpy()
        g['seg']=np.cumsum(cut)
        for seg,a in g[moving].groupby('seg'):
            if len(a)<sel['min_points']:continue
            a=a.reset_index(drop=True);xy=a[['Longitude','Latitude']].to_numpy()*scl
            # Search each hour; each window <=8h and ends at first ~60km displacement.
            starts=[0];last=float(a.epoch.iloc[0])
            for i,t in enumerate(a.epoch):
                if t-last>=3600:starts.append(i);last=t
            for i in starts:
                dist=np.linalg.norm(xy[i:]-xy[i],axis=1);idx=np.flatnonzero(dist>=sel['target_displacement_m'])
                j=i+int(idx[0]) if len(idx) else len(a)-1
                if j-i+1<sel['min_points'] or dist[j-i]<sel['min_displacement_m']:continue
                track=a.iloc[i:j+1].copy();duration=float(track.epoch.iloc[-1]-track.epoch.iloc[0])
                if not 0<duration<=8*3600:continue
                begin=track.iloc[0];end=track.iloc[-1]
                frame=Frame([begin.Longitude,begin.Latitude],[end.Longitude,end.Latitude]);horizon=max(4*3600,sel['horizon_factor']*frame.length/config['graph']['nominal_speed_m_s'])
                if horizon>sel['max_horizon_s'] or begin.epoch+horizon>env.t1:rejections['horizon_outside_data']+=1;continue
                case=dict(case_id=f'dk_{int(mmsi)}_{int(begin.epoch)}',mmsi=int(mmsi),ship_type=str(begin['Ship type']),ship_length_m=float(begin.Length) if np.isfinite(begin.Length) else None,start=[float(begin.Longitude),float(begin.Latitude)],target=[float(end.Longitude),float(end.Latitude)],epoch=float(begin.epoch),start_utc=pd.Timestamp(begin.epoch,unit='s',tz='UTC').isoformat(),end_utc=pd.Timestamp(end.epoch,unit='s',tz='UTC').isoformat(),duration_s=duration,horizon_s=float(horizon),displacement_m=frame.length,length_m=float(np.linalg.norm(np.diff(xy[i:j+1],axis=0),axis=1).sum()),positions=len(track),median_gap_s=float(track.epoch.diff().median()),max_gap_s=float(track.epoch.diff().max()),corridor_half_width_m=sel['corridor_half_width_m'],ais_source_dir=config['ais_dir'])
                proposals.append((case,track))
    # Round-robin by vessel so the candidate cap does not concentrate on one vessel.
    groups={}
    for case,track in sorted(proposals,key=lambda z:(z[0]['mmsi'],-z[0]['displacement_m'],z[0]['epoch'])):groups.setdefault(case['mmsi'],[]).append((case,track))
    ordered=[]
    while groups and len(ordered)<sel['max_candidates']:
        for m in list(groups):
            ordered.append(groups[m].pop(0))
            if not groups[m]:del groups[m]
            if len(ordered)>=sel['max_candidates']:break
    qualified=[];tracks={};logs=[]
    for ci,(case,track) in enumerate(ordered):
        frame=Frame(case['start'],case['target'])
        try:
            case['coverage']=env.coverage(frame,case,sel['coverage_spacing_m'])
            first=track.iloc[0];h,u,v=env.at(case['epoch'],np.array([case['start']]))[0]
            if not 0<=first.COG<360:raise CoverageError('invalid_initial_cog')
            cog=np.deg2rad(first.COG);water=np.array([first.SOG*1852/3600*np.sin(cog)-u,first.SOG*1852/3600*np.cos(cog)-v]);speed=float(np.linalg.norm(water))
            if not config['model']['min_speed_m_s']<=speed<=config['model']['max_speed_m_s']:raise CoverageError('initial_speed_outside_reference_range')
            heading=float(first.Heading);water_bearing=float(np.rad2deg(np.arctan2(water[0],water[1]))%360)
            reliable=np.isfinite(heading) and 0<=heading<360 and abs((heading-water_bearing+180)%360-180)<=45
            used_heading=heading if reliable else water_bearing
            en=np.array([np.sin(np.deg2rad(used_heading)),np.cos(np.deg2rad(used_heading))]);local=frame.vector_local(en)
            case['initial_state']=dict(sog_knots=float(first.SOG),cog_deg=float(first.COG),reported_heading_deg=heading if np.isfinite(heading) else None,speed_through_water_m_s=speed,heading_local_rad=float(np.arctan2(local[1],local[0])),heading_used_deg=used_heading,heading_method='AIS heading within 45deg of water-velocity bearing' if reliable else 'water-velocity bearing proxy; leeway neglected',measured_heading_validated=False)
            # Fixed spatial stencil; full temporal horizon; no routing outcome involved.
            xx,yy=np.meshgrid(np.linspace(0,frame.length,9),np.linspace(-case['corridor_half_width_m'],case['corridor_half_width_m'],5));ll=frame.geo(np.column_stack((xx.ravel(),yy.ravel())))
            ts=np.linspace(case['epoch'],case['epoch']+case['horizon_s'],int(np.ceil(case['horizon_s']/3600))+1)
            fields=np.stack([env.at(t,ll) for t in ts]);change=fields-fields[0]
            scale=np.array([config['model']['exposure_wave_scale_m'],config['model']['exposure_current_scale_m_s'],config['model']['exposure_current_scale_m_s']])
            case['variability_rms']=float(np.sqrt(np.mean((change/scale)**2)))
            case['qualified_environment']=True;case['reference_vessel_only']=True
            case['environment_series']=dict(utc=[pd.Timestamp(t,unit='s',tz='UTC').isoformat() for t in ts],mean=fields.mean(1).tolist(),minimum=fields.min(1).tolist(),maximum=fields.max(1).tolist())
            qualified.append(case);tracks[case['case_id']]=track
            logs.append(dict(case_id=case['case_id'],status='qualified_corridor'))
        except CoverageError as e:
            rejections[str(e)]+=1;logs.append(dict(case_id=case['case_id'],status='rejected',reason=str(e)))
        if ci%25==0:print('Coverage',ci+1,'/',len(ordered),'qualified',len(qualified),flush=True)
    # One candidate per vessel: highest displacement, then earliest UTC (no optimizer leakage).
    unique={}
    for case in sorted(qualified,key=lambda c:(-c['displacement_m'],c['epoch'])):unique.setdefault(case['mmsi'],case)
    cohort=sorted(unique.values(),key=lambda c:(c['variability_rms'],c['case_id']))
    if cohort:
        q1,q2=np.quantile([c['variability_rms'] for c in cohort],[1/3,2/3])
        for c in cohort:c['variability_group']='low' if c['variability_rms']<=q1 else ('high' if c['variability_rms']>=q2 else 'middle')
        rng=np.random.default_rng(sel.get('selection_seed',20261117));selected=[]
        excluded=set(sel.get('excluded_pilot_mmsi',[]));per_group=sel['max_cases']//3
        for group in ['low','middle','high']:
            pool=[c for c in cohort if c['variability_group']==group and c['mmsi'] not in excluded]
            if len(pool)<per_group:raise ValueError('Too few eligible vessels in variability stratum '+group)
            indices=rng.choice(len(pool),per_group,replace=False)
            selected.extend(pool[i] for i in indices)
        selected=sorted(selected,key=lambda c:(c['variability_rms'],c['case_id']))
    else:q1=q2=None;selected=[]
    for case in selected:
        case['departure_date_utc']=case['start_utc'][:10]
        case['source_archives']=[str(p) for p in sorted(Path(config['ais_dir']).glob('*.zip')) if case['start_utc'][:10]<=p.stem.replace('aisdk-','')<=case['end_utc'][:10]]
        filename=case['case_id']+'_ais.csv';tracks[case['case_id']].to_csv(out/filename,index=False)
        case['ais_track_file']=filename;case['ais_track_sha256']=sha256(out/filename)
    pilot_indices=np.unique(np.rint(np.linspace(0,len(selected)-1,min(config.get('validation',{}).get('pilot_cases',5),len(selected)))).astype(int)) if selected else []
    manifest=dict(schema_version=2,configuration_sha256=fingerprint(config),environment_sha256={k:env.metadata[k]['sha256'] for k in ['waves','currents']},selection_rules=sel,proposal_count=len(proposals),tested_count=len(ordered),qualified_corridors=len(qualified),qualified_vessels=len(cohort),variability_terciles=[q1,q2],rejections=dict(rejections),cases=selected,pilot_case_ids=[selected[i]['case_id'] for i in pilot_indices],ready=len(selected)>=sel['min_cases'],preparation_s=time.perf_counter()-started)
    write_json(out/'manifest.json',manifest);write_json(out/'selection_log.json',logs);write_json(out/'eligible_cohort.json',cohort);write_json(out/'config_used.json',config)
    print('Selected',len(selected),'cases; ready =',manifest['ready'],flush=True)
    return manifest
