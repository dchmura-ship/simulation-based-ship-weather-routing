"""Speed-controlled reference vessel. No claim of hull/engine calibration."""
import numpy as np
from .common import Frame,angle_diff,arrival_fraction
from .environment import CoverageError

def rates(speed,wave,current,model):
    """Quasi-steady resistance -> shaft demand; SFOC -> kg/s; exposure -> dimensionless."""
    k=model['design_shaft_power_kw']*1000*model['propulsive_efficiency']/model['design_speed_m_s']**3
    resistance=k*speed**2*(1+model['wave_resistance_factor']*(wave/model['wave_scale_m'])**2)
    shaft_kw=resistance*speed/model['propulsive_efficiency']/1000
    fuel_rate=(shaft_kw+model['hotel_power_kw'])*model['sfoc_g_kwh']/3.6e6
    exposure=(wave/model['exposure_wave_scale_m'])**2+model['exposure_current_weight']*(np.linalg.norm(current,axis=-1)/model['exposure_current_scale_m_s'])**2
    return fuel_rate,exposure,shaft_kw

def bounds(config,case):
    n=config['simulation']['control_waypoints'];w=case['corridor_half_width_m']
    return np.r_[np.full(n,-w),np.full(n+1,config['model']['min_speed_m_s'])],np.r_[np.full(n,w),np.full(n+1,config['model']['max_speed_m_s'])]

def decode(x,config,case):
    n=config['simulation']['control_waypoints'];frame=Frame(case['start'],case['target'])
    x=np.asarray(x,float)
    if len(x)!=2*n+1:raise ValueError('Genome dimension mismatch')
    xy=np.column_stack((np.linspace(0,frame.length,n+2),np.r_[0,x[:n],0]))
    return frame,xy,x[n:]

def convert_path(path,config,case):
    """Deterministic station resampling, not moving-average smoothing; validate afterwards."""
    if not path or path.get('status')!='found':return None
    points=np.asarray(path['local_path']);n=config['simulation']['control_waypoints']
    # Multiple lateral moves at the same longitudinal station: preserve the last one.
    unique={float(p[0]):float(p[1]) for p in points}
    stations=np.array(sorted(unique));lateral=np.array([unique[s] for s in stations])
    if np.any(np.diff(points[:,0])<-1e-6):raise ValueError('Backtracking path not representable by station controller')
    length=Frame(case['start'],case['target']).length
    y=np.interp(np.linspace(0,length,n+2)[1:-1],stations,lateral)
    return np.r_[y,np.full(n+1,config['graph']['nominal_speed_m_s'])]

def simulate(x,case,env,config,dt=None,record=False):
    m=config['model'];s=config['simulation'];dt=float(dt or s['dt_s'])
    frame,waypoints,speeds=decode(x,config,case);goal=waypoints[-1];lo,hi=bounds(config,case)
    pos=np.zeros(2);v=float(case['initial_state']['speed_through_water_m_s'])
    heading=float(case['initial_state']['heading_local_rad']);elapsed=0.;F=np.zeros(3);power_max=0.;reason='horizon_exhausted'
    index=1;track=[];minimum=frame.length
    if record:track.append([0,*case['start'],v,heading,0])
    if not np.isfinite(x).all() or np.any(x<lo-1e-8) or np.any(x>hi+1e-8):reason='control_constraint'
    else:
        while elapsed<case['horizon_s']-1e-8:
            step=min(dt,case['horizon_s']-elapsed)
            if index<len(waypoints)-1 and np.linalg.norm(pos-waypoints[index])<=s['waypoint_radius_m']:index+=1
            try:h,u,vv=env.at(case['epoch']+elapsed,frame.geo([pos]))[0]
            except CoverageError as e:reason=str(e);break
            current=frame.vector_local([u,vv]);cmd=speeds[index-1]
            direction=waypoints[index]-pos;direction=direction/max(np.linalg.norm(direction),1e-12)
            # Ground-track guidance with current feedforward; finite course slew, no Nomoto claim.
            desired=direction*cmd-current
            desired_heading=np.arctan2(desired[1],desired[0])
            delta=float(np.clip(angle_diff(desired_heading,heading),-np.deg2rad(m['turn_rate_deg_s'])*step,np.deg2rad(m['turn_rate_deg_s'])*step))
            new_heading=heading+delta;mid_heading=heading+.5*delta
            new_v=cmd+(v-cmd)*np.exp(-step/m['speed_response_s'])
            avg_v=cmd+(v-cmd)*m['speed_response_s']/step*(1-np.exp(-step/m['speed_response_s']))
            nxt=pos+step*avg_v*np.array([np.cos(mid_heading),np.sin(mid_heading)])+step*current
            fraction=arrival_fraction(pos,nxt,goal,s['goal_radius_m'])
            frac=1. if fraction is None else fraction
            used=step*frac;nxt=pos+(nxt-pos)*frac
            # Sample every <=250 m, and midpoint. Validate all segment samples in real UTC.
            ncheck=max(2,int(np.ceil(np.linalg.norm(nxt-pos)/s['max_segment_check_m'])))
            fractions=np.linspace(0,1,ncheck+1)
            points=pos+fractions[:,None]*(nxt-pos)
            if np.any((points[:,0]<-1e-6)|(points[:,0]>frame.length+1e-6)|(np.abs(points[:,1])>case['corridor_half_width_m']+1e-6)):
                reason='outside_corridor';break
            try:fields=env.at(case['epoch']+elapsed+fractions*used,frame.geo(points))
            except CoverageError as e:reason=str(e);break
            # Segment quadrature; speed response re-evaluated for partial arrival step.
            vs=cmd+(v-cmd)*np.exp(-fractions*used/m['speed_response_s'])
            fuel,exposure,power=rates(vs,fields[:,0],fields[:,1:],m)
            power_max=max(power_max,float(np.max(power)))
            if power_max>m['max_shaft_power_kw']*(1+1e-9):reason='power_constraint';break
            F+=np.array([np.trapezoid(fuel,fractions)*used,used,np.trapezoid(exposure,fractions)*used])
            vec=nxt-pos;alpha=np.clip(np.dot(goal-pos,vec)/max(np.dot(vec,vec),1e-20),0,1)
            minimum=min(minimum,float(np.linalg.norm(pos+alpha*vec-goal)))
            # Detect waypoint passages between endpoints, too.
            while index<len(waypoints)-1:
                hit=arrival_fraction(pos,nxt,waypoints[index],s['waypoint_radius_m'])
                if hit is None:break
                index+=1
            pos=nxt;elapsed+=used;heading+=delta*frac;v=cmd+(v-cmd)*np.exp(-used/m['speed_response_s'])
            if record:track.append([elapsed,*frame.geo(pos),v,heading,float(np.max(power))])
            if fraction is not None:reason='arrived';break
    final=float(np.linalg.norm(pos-goal));feasible=reason=='arrived'
    violation=0. if feasible else max(0,(final-s['goal_radius_m'])/max(frame.length,1))+1+float(reason!='horizon_exhausted')
    result=dict(F=F.tolist(),G=float(violation),feasible=feasible,arrival_time_s=elapsed if feasible else None,elapsed_s=elapsed,final_error_m=final,min_error_m=minimum,reason=reason,power_max_kw=power_max,fuel_model_kg=float(F[0]),co2_model_kg=float(F[0]*m['co2_kg_per_kg_fuel']),fuel_energy_mj=float(F[0]*m['fuel_lhv_mj_kg']),model_calibrated=False)
    if record:result['track']=track
    return result

def scales(case,config):
    h=case['horizon_s'];m=config['model']
    fuel=(m['max_shaft_power_kw']+m['hotel_power_kw'])*m['sfoc_g_kwh']/3.6e6*h
    cov=case['coverage'];wave=cov['VHM0']['max'];u=max(abs(cov['uo']['min']),abs(cov['uo']['max']));v=max(abs(cov['vo']['min']),abs(cov['vo']['max']))
    exposure=(wave/m['exposure_wave_scale_m'])**2+m['exposure_current_weight']*(u*u+v*v)/m['exposure_current_scale_m_s']**2
    return np.array([max(fuel,1e-6),h,max(exposure*h,1e-6)])
