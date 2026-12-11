"""Frozen rudder/shaft-power sequence; compiled adaptive difference operator."""
import math
import numpy as np

def coordinates(case):
    lon,lat=case['start']; scale=np.array([6371000*np.cos(np.deg2rad(lat))*np.pi/180,6371000*np.pi/180])
    target=(np.asarray(case['target'])-case['start'])*scale
    return scale,target

def thrust(power,speed,m):
    # Ideal actuator disk with an explicit drivetrain efficiency. Solve
    # 2*rho*A*vi*(v+vi)^2 = eta*P. No division by ship speed.
    q=np.maximum(power,0)*m['eta']/(2*m['rho']*m['disk_area_m2'])
    vi=np.cbrt(q)
    for _ in range(8):
        f=vi*(speed+vi)**2-q; df=(speed+vi)*(speed+3*vi)
        vi=np.maximum(0,vi-np.divide(f,df,out=np.zeros_like(q),where=df>0))
    return 2*m['rho']*m['disk_area_m2']*vi*(speed+vi)

def wave_resistance(heading,e,m):
    """STAwave-1 formula, equivalent total-sea reference assumption, head sector only.

    No extrapolated angular weighting or hidden speed floor. Applicability flags
    are recorded separately; this is not a calibrated seakeeping model.
    """
    head=np.cos(e[:,3]-heading)>=np.cos(np.pi/4)
    return head*m['rho']*9.80665*e[:,0]**2*m['beam_m']/16*np.sqrt(m['beam_m']/m['bow_waterline_m'])

def derivative(s,u,e,m):
    v=s[:,2]; psi=s[:,3]; r=s[:,4]; p=u[:,1]*m['max_shaft_w']
    out=np.empty_like(s)
    out[:,0]=v*np.sin(psi)+e[:,1]; out[:,1]=v*np.cos(psi)+e[:,2]
    out[:,2]=(thrust(p,v,m)-m['drag_n_s2_m2']*v*np.abs(v)-wave_resistance(psi,e,m))/m['mass_kg']
    out[:,3]=r
    out[:,4]=(m['nomoto_K_s_inv']*(np.maximum(v,0)/m['reference_speed_m_s'])*u[:,0]-r)/m['nomoto_T_s']
    return out

def simulate_midpoint_reference(controls,case,env,config,field=None,dt=None,trace=False):
    controls=np.asarray(controls,float)
    if controls.ndim==2: controls=controls[None,:,:]
    n,N,_=controls.shape; sim=config['simulation']; m=config['model']; hold=sim['hold_s']; step=dt or sim['dt_s']
    if N!=math.ceil(case['horizon_s']/hold): raise ValueError('control_horizon_shape')
    if step<=0 or step>m['nomoto_T_s']/2: raise ValueError('numerical_step')
    scale,target=coordinates(case); init=case['initial_state']
    s=np.tile([0,0,init['speed_through_water_m_s'],np.deg2rad(init['heading_used_deg']),0.],(n,1))
    status=np.full(n,'running',object); t=np.zeros(n); fuel=np.zeros(n); exposure=np.zeros(n); shaft=np.zeros(n)
    invalid=~np.isfinite(controls).all(axis=(1,2)); status[invalid]='invalid_controls'
    status[(np.abs(controls[:,:,0])>np.deg2rad(m['rudder_limit_deg'])+1e-12).any(axis=1)]='rudder_limit'
    status[((controls[:,:,1]<0)|(controls[:,:,1]>1)).any(axis=1)]='power_limit'
    dmin=np.full(n,np.linalg.norm(target)); status[(status=='running')&(dmin<=sim['goal_radius_m'])]='arrived'
    traces=[]; calls=0;wave_regime_s=np.zeros(n)
    while np.any(status=='running'):
        ix=np.flatnonzero(status=='running'); ss=s[ix]; tt=t[ix]
        kk=np.minimum((tt/hold+1e-10).astype(int),N-1); uu=controls[ix,kk]
        h=np.minimum(np.minimum(step,(kk+1)*hold-tt),case['horizon_s']-tt)
        ll=case['start']+ss[:,:2]/scale
        ee,err=env.sample(case['epoch']+tt,ll[:,0],ll[:,1],field); calls+=len(ix)
        ok=err=='ok'; status[ix[~ok]]=err[~ok]
        ix=ix[ok]; ss=ss[ok]; tt=tt[ok]; uu=uu[ok]; h=h[ok]; ee=ee[ok]
        if not len(ix): continue
        mid=ss+.5*h[:,None]*derivative(ss,uu,ee,m); llmid=case['start']+mid[:,:2]/scale
        em,err=env.sample(case['epoch']+tt+h/2,llmid[:,0],llmid[:,1],field); calls+=len(ix)
        ok=err=='ok'; status[ix[~ok]]=err[~ok]
        ix=ix[ok];ss=ss[ok];tt=tt[ok];uu=uu[ok];h=h[ok];mid=mid[ok];em=em[ok]
        if not len(ix): continue
        nxt=ss+h[:,None]*derivative(mid,uu,em,m)
        # First intersection of the piecewise-linear numerical path with goal circle.
        d=nxt[:,:2]-ss[:,:2]; a=np.sum(d*d,axis=1); b=2*np.sum((ss[:,:2]-target)*d,axis=1)
        c=np.sum((ss[:,:2]-target)**2,axis=1)-sim['goal_radius_m']**2; disc=b*b-4*a*c
        frac=np.ones(len(ix)); roots=np.divide(-b-np.sqrt(np.maximum(disc,0)),2*a,out=np.full(len(ix),np.inf),where=a>0)
        hit=(disc>=0)&(roots>=0)&(roots<=1); frac[hit]=roots[hit]
        nxt=ss+frac[:,None]*(nxt-ss); actual=h*frac
        # Check endpoint too; domain violations cannot silently count as arrival.
        endll=case['start']+nxt[:,:2]/scale
        _,err=env.sample(case['epoch']+tt+actual,endll[:,0],endll[:,1],field); calls+=len(ix)
        bad=err!='ok';status[ix[bad]]=err[bad]
        numerical=(~np.isfinite(nxt).all(axis=1)); status[ix[numerical]]='numerical_failure'
        reverse=nxt[:,2]<0;status[ix[reverse]]='reverse_motion_outside_model'
        too_fast=nxt[:,2]>m['max_speed_m_s'];status[ix[too_fast]]='speed_limit'
        accepted=~(bad|numerical|too_fast|reverse)
        ai=ix[accepted]; prev=ss[accepted,:2]; end=nxt[accepted,:2]; seg=end-prev
        lam=np.clip(np.divide(np.sum((target-prev)*seg,axis=1),np.sum(seg*seg,axis=1),out=np.zeros(len(ai)),where=np.sum(seg*seg,axis=1)>0),0,1)
        dmin[ai]=np.minimum(dmin[ai],np.linalg.norm(prev+lam[:,None]*seg-target,axis=1))
        s[ai]=nxt[accepted];t[ai]+=actual[accepted]
        energy=uu[accepted,1]*m['max_shaft_w']*actual[accepted]/1e6
        shaft[ai]+=energy
        fuel[ai]+=(energy/3.6+m['hotel_kw']*actual[accepted]/3600)*m['sfoc_kg_kwh']
        exposure[ai]+=(em[accepted,0]/sim['exposure_scale_m'])**2*actual[accepted]
        # Screening proxies, not a validation of the required small heave/pitch.
        regime=(em[accepted,0]>2.25*np.sqrt(m['length_pp_m']/100))|(9.80665*em[accepted,4]**2/(2*np.pi)>m['length_pp_m']*.5)
        wave_regime_s[ai]+=regime*actual[accepted]
        status[ix[hit&accepted]]='arrived'
        status[(status=='running')&(t>=case['horizon_s']-1e-8)]='horizon'
        if trace:
            for j in np.flatnonzero(accepted):
                traces.append([int(ix[j]),float(t[ix[j]]),*s[ix[j]].tolist(),*uu[j].tolist(),*em[j].tolist()])
    results=[]
    for i in range(n):
        results.append(dict(success=status[i]=='arrived',reason=status[i],fuel_kg=fuel[i],time_s=t[i],exposure_s=exposure[i],shaft_energy_mj=shaft[i],chemical_energy_mj=fuel[i]*m['lhv_mj_kg'],co2_kg=fuel[i]*m['co2_kg_kg'],final_distance_m=np.linalg.norm(s[i,:2]-target),min_distance_m=dmin[i],wave_screening_exceedance_fraction=wave_regime_s[i]/max(t[i],1),state=s[i].tolist()))
    return results,traces

_executors={}
def warm_engine(case,env,config):
    import copy
    probe=copy.deepcopy(case);probe['target']=list(probe['start'])
    controls=np.zeros((math.ceil(case['horizon_s']/config['simulation']['hold_s']),2))
    simulate(controls,probe,env,config)

def simulate(controls,case,env,config,field=None,dt=None,trace=False):
    from kernel import voyage
    from concurrent.futures import ThreadPoolExecutor
    controls=np.asarray(controls,dtype=float)
    if controls.ndim==2:controls=controls[None,:,:]
    if controls.ndim!=3 or controls.shape[2]!=2:raise ValueError('control_shape')
    sim=config['simulation'];m=config['model'];hold=sim['hold_s'];step=float(sim['dt_s'] if dt is None else dt)
    if controls.shape[1]!=math.ceil(case['horizon_s']/hold):raise ValueError('control_horizon_shape')
    if step<=0:raise ValueError('numerical_step')
    # Cache a read-only layout; the existing interpolator is independently tested.
    if not hasattr(env,'_compiled_grid'):
        if hasattr(env,'values'):
            e=env.values;g=tuple(np.full((1,1,1),x,dtype=float) for x in [e[0],e[1],e[2],np.sin(e[3]),np.cos(e[3]),e[4]])
            env._compiled_grid=((np.array([0.,1.]),)*18,g,True)
        else:
            names=['VHM0','uo','vo','dir_sin','dir_cos','VTM10'];base=env.fields[names[0]]
            g=tuple(np.ascontiguousarray(env.fields[n].values,dtype=float) for n in names)
            axes=tuple(a for name in names for a in env.fields[name].axes)
            env._compiled_grid=(axes,g,False)
    axes,grid,constant=env._compiled_grid
    scale,target=coordinates(case);init=case['initial_state'];initial=np.array([0.,0.,init['speed_through_water_m_s'],np.deg2rad(init['heading_used_deg']),0.])
    geo=np.array([*case['start'],*scale,case['epoch']])
    params=np.array([m[k] for k in ['mass_kg','rho','disk_area_m2','eta','drag_n_s2_m2','max_shaft_w','reference_speed_m_s','nomoto_T_s','nomoto_K_s_inv','max_speed_m_s','beam_m','bow_waterline_m','length_pp_m']]+[sim['exposure_scale_m'],np.deg2rad(m['rudder_limit_deg']),m['hotel_kw'],m['sfoc_kg_kwh']])
    atol=np.asarray(sim.get('atol',[1e-4,1e-4,1e-8,1e-9,1e-11,1e-5]),float);rtol=sim.get('rtol',1e-8)
    fields=field if isinstance(field,(list,tuple)) else [field]*len(controls)
    if len(fields)!=len(controls):raise ValueError('field_batch_shape')
    def one(i):
        f=fields[i]
        if f is None:w=np.zeros((3,1,3));phase=np.zeros((3,1));amp=np.zeros(3)
        else:w=f.w;phase=f.phase;amp=f.amp
        return voyage(controls[i],initial,geo,target,case['horizon_s'],hold,step,sim['goal_radius_m'],params,atol,rtol,axes,grid,constant,w,phase,amp,trace)
    workers=config['execution']['workers']
    # Warm compilation before concurrent entry; compilation is counted in prepare.
    if len(controls)>1 and workers>1:
        if workers not in _executors:_executors[workers]=ThreadPoolExecutor(max_workers=workers,thread_name_prefix='exp3-compiled')
        if not getattr(env,'_jit_ready',False):
            first=one(0);output=[first,*_executors[workers].map(one,range(1,len(controls)))]
        else:output=list(_executors[workers].map(one,range(len(controls))))
    else:output=[one(i) for i in range(len(controls))]
    env._jit_ready=True
    reasons=['running','arrived','horizon','outside_time','outside_domain','missing_data','invalid_wave_direction_or_period','invalid_controls','rudder_limit','power_limit','numerical_failure','reverse_motion_outside_model','speed_limit']
    results=[];traces=[]
    for i,(a,s,tr) in enumerate(output):
        status=int(a[0]);fuel=a[2]
        results.append(dict(success=status==1,reason=reasons[status],fuel_kg=fuel,time_s=a[1],exposure_s=a[4],shaft_energy_mj=a[3],chemical_energy_mj=fuel*m['lhv_mj_kg'],co2_kg=fuel*m['co2_kg_kg'],final_distance_m=float(np.linalg.norm(s[:2]-target)),min_distance_m=a[5],wave_screening_exceedance_fraction=a[6],state=s.tolist(),accepted_steps=int(a[7]),rejected_steps=int(a[8])))
        if trace:
            tr[:,0]=i;traces.extend(tr.tolist())
    return results,traces
