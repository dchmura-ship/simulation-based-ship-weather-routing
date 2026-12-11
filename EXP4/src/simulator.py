import time
import numpy as np
from pyproj import CRS,Transformer
from environment import Environment

class Simulator:
    def __init__(self,c,case,scenario,env=None):
        self.c=c; self.p=c['simulation']; self.case=case; self.scenario=scenario; self.env=env or Environment()
        self.sample=getattr(self.env,'sample_dynamics',self.env.sample)
        crs=CRS.from_proj4(f'+proj=aeqd +lat_0={case["lat"]} +lon_0={case["lon"]} +datum=WGS84 +units=m')
        self.forward=Transformer.from_crs(4326,crs,always_xy=True); self.inverse=Transformer.from_crs(crs,4326,always_xy=True)
        self.goal=np.array(self.forward.transform(case['goal_lon'],case['goal_lat']))
        # Identical physical initial state for all scenarios: subtract the actual current.
        e=self.sample(case['start_utc_s'],case['lon'],case['lat'],'full')
        if any(bool(e[k]) for k in ['outside','land_mask_proxy','missing']): raise ValueError('Invalid initial environmental sample')
        cog=np.deg2rad(case['cog_deg']); vx=case['sog_ms']*np.sin(cog)-float(e['uo']); vy=case['sog_ms']*np.cos(cog)-float(e['vo'])
        self.speed0=float(np.hypot(vx,vy)); self.heading0=float(np.arctan2(vy,vx)); self.calls=0; self.seconds=0.
    def evaluate(self,X,trace=False):
        started=time.perf_counter(); X=np.atleast_2d(X); n,D=X.shape; self.calls+=n
        p=self.p; dt=p['dt_s']; steps=int(p['horizon_s']/dt); blocks=D//2
        if D%2 or steps%blocks: raise ValueError('Control blocks must divide the fixed integration grid')
        x=np.zeros(n); y=np.zeros(n); psi=np.full(n,self.heading0); r=np.zeros(n); speed=np.full(n,self.speed0)
        fuel=np.zeros(n); energy=np.zeros(n); wave_exp=np.zeros(n); curr_exp=np.zeros(n); elapsed=np.zeros(n)
        status=np.full(n,'horizon_goal_miss',dtype=object); active=np.ones(n,dtype=bool); reached=np.zeros(n,dtype=bool)
        traces=[[] for _ in range(n)] if trace else None
        cached_environment=None
        speed_decay=np.exp(-dt/p['speed_T_s']); decay=np.exp(-dt/p['nomoto_T_s'])
        for k in range(steps):
            if not active.any(): break
            if cached_environment is None or trace: lon,lat=self.inverse.transform(x,y)
            e=cached_environment if cached_environment is not None else self.sample(self.case['start_utc_s']+k*dt,lon,lat,self.scenario)
            for mask,label in [(e['outside'],'outside_domain'),(e['land_mask_proxy'],'land_mask_proxy'),(e['missing'],'missing_data')]:
                bad=active&mask; status[bad]=label; active[bad]=False
            ix=np.flatnonzero(active)
            if trace:
                for j in ix: traces[j].append([float(lon[j]),float(lat[j]),float(k*dt)])
            if not len(ix): break
            block=min(blocks-1,k*blocks//steps); delta=X[ix,2*block]; power=X[ix,2*block+1]
            hs=e['VHM0'][ix]; direction=np.arctan2(e['wave_sin'][ix],e['wave_cos'][ix]); wave_from=np.pi/2-direction
            factor=1+p['wave_direction_weight']*np.abs(np.cos(psi[ix]-wave_from))
            target=self.speed0*(power/0.65)**(1/3)/(1+p['wave_speed_coeff_per_m2']*hs**2)
            speed[ix]=target+(speed[ix]-target)*speed_decay
            steady=p['nomoto_K_per_s']*delta
            dpsi=steady*dt+(r[ix]-steady)*p['nomoto_T_s']*(1-decay)
            midpsi=psi[ix]+dpsi/2; psi[ix]+=dpsi; r[ix]=steady+(r[ix]-steady)*decay
            dx=dt*(speed[ix]*np.cos(midpsi)+e['uo'][ix]); dy=dt*(speed[ix]*np.sin(midpsi)+e['vo'][ix])
            # First intersection with arrival circle, including crossing within a step.
            gx=x[ix]-self.goal[0]; gy=y[ix]-self.goal[1]; a=dx*dx+dy*dy; b=2*(gx*dx+gy*dy); cc=gx*gx+gy*gy-p['arrival_radius_m']**2
            discriminant=b*b-4*a*cc; root=(-b-np.sqrt(np.maximum(discriminant,0)))/(2*np.maximum(a,1e-20))
            hit=(discriminant>=0)&(root>=0)&(root<=1); fraction=np.where(hit,root,1.)
            x[ix]+=dx*fraction; y[ix]+=dy*fraction; actual_dt=dt*fraction; elapsed[ix]+=actual_dt
            load=power**3
            energy[ix]+=load*actual_dt
            fuel[ix]+=load*(1+p['wave_load_coeff_per_m2']*hs**2*factor)*(1+p['maneuver_coeff_per_rad']*np.abs(delta))*actual_dt
            wave_exp[ix]+=(hs/p['exposure_wave_scale_m'])**2*factor*actual_dt
            curr_exp[ix]+=(np.hypot(e['uo'][ix],e['vo'][ix])/p['exposure_current_scale_ms'])**2*actual_dt
            # Check endpoint even for a route arriving at the final step.
            ln,lt=self.inverse.transform(x[ix],y[ix]); end=self.sample(self.case['start_utc_s']+elapsed[ix],ln,lt,self.scenario)
            invalid=end['outside']|end['land_mask_proxy']|end['missing']
            bad=ix[invalid]
            status[bad]=np.where(end['outside'][invalid],'outside_domain',np.where(end['land_mask_proxy'][invalid],'land_mask_proxy','missing_data'))
            active[bad]=False
            arrived=ix[hit&~invalid]; status[arrived]='arrived'; reached[arrived]=True; active[arrived]=False
            # Non-arriving active trajectories have elapsed == (k+1)*dt exactly.
            # Their endpoint environment is the next step's initial environment.
            cached_environment={}
            for key,value in end.items():
                array=np.zeros(n,dtype=value.dtype); array[ix]=value; cached_environment[key]=array
        distance=np.hypot(x-self.goal[0],y-self.goal[1]); exposure=wave_exp+curr_exp
        G=np.maximum(distance-p['arrival_radius_m'],0)
        G[reached]=0.0  # Circle intersection is authoritative; avoid roundoff >0 at the boundary.
        # A missing/invalid environment can never be feasible or outrank a valid miss.
        failed=np.array([s not in ['arrived','horizon_goal_miss'] for s in status]); G[failed]+=1e6; G[~reached]=np.maximum(G[~reached],1e-6)
        F=np.column_stack([fuel,exposure]); metrics=[]
        for j in range(n):
            row={'fuel_proxy_s':float(fuel[j]),'co2_proxy':float(fuel[j]*p['co2_proxy_factor']),'energy_proxy_s':float(energy[j]),'wave_exposure_s':float(wave_exp[j]),'current_exposure_s':float(curr_exp[j]),'exposure_s':float(exposure[j]),'arrival_time_s':float(elapsed[j]) if reached[j] else None,'distance_m':float(distance[j]),'feasible':bool(reached[j]),'reason':str(status[j])}
            if trace:
                ln,lt=self.inverse.transform(x[j],y[j]); traces[j].append([float(ln),float(lt),float(elapsed[j])]); row['trajectory']=traces[j]
            metrics.append(row)
        self.seconds+=time.perf_counter()-started
        return F,G[:,None],metrics

