"""Time-labelled Dijkstra (A* with h=0); approximate pruning by arrival time bins."""
import time
from heapq import heappop,heappush
from itertools import count
import numpy as np
from .common import Frame
from .environment import CoverageError
from .model import rates,scales
from .resources import measured

def edge_cost(a,b,departure,case,frame,env,config,dynamic):
    vector=b-a;length=float(np.linalg.norm(vector));unit=vector/length
    speed=config['graph']['nominal_speed_m_s']
    n=max(2,int(np.ceil(length/config['graph']['edge_sample_spacing_m'])))
    fractions=np.linspace(0,1,n+1);loc=a+fractions[:,None]*vector;geo=frame.geo(loc)
    duration=length/speed;offsets=fractions*duration;ground=np.full(n+1,speed)
    for _ in range(8):
        times=case['epoch']+departure+offsets if dynamic else np.full(n+1,case['epoch'])
        fields=env.at(times,geo);current=frame.vector_local(fields[:,1:]);parallel=current@unit
        cross=current[:,0]*unit[1]-current[:,1]*unit[0]
        if np.any(np.abs(cross)>=speed):raise CoverageError('edge_uncontrollable_cross_current')
        ground=np.sqrt(speed*speed-cross*cross)+parallel
        if np.any(ground<=0):raise CoverageError('edge_nonpositive_progress')
        new_offsets=np.r_[0,np.cumsum(.5*(1/ground[:-1]+1/ground[1:])*length/n)]
        new_duration=float(new_offsets[-1]);error=float(np.max(np.abs(new_offsets-offsets)))
        offsets=new_offsets;duration=new_duration
        if error<.01:break
    else:raise CoverageError('edge_travel_time_not_converged')
    if departure+duration>case['horizon_s']:raise CoverageError('horizon_exhausted')
    times=case['epoch']+departure+offsets if dynamic else np.full(n+1,case['epoch'])
    fields=env.at(times,geo)
    fuel,exposure,power=rates(speed,fields[:,0],fields[:,1:],config['model'])
    if np.max(power)>config['model']['max_shaft_power_kw']:raise CoverageError('power_constraint')
    objectives=np.array([np.trapezoid(fuel/ground,fractions)*length,duration,np.trapezoid(exposure/ground,fractions)*length])
    return float(np.dot(config['analysis']['weights'],objectives/scales(case,config))),duration

@measured
def search(case,env,config,spacing,time_bin,dynamic):
    started=time.perf_counter();frame=Frame(case['start'],case['target']);w=case['corridor_half_width_m']
    xs=np.linspace(0,frame.length,int(np.ceil(frame.length/spacing))+1)
    ys=np.linspace(-w,w,2*int(np.ceil(w/spacing))+1)
    mid=len(ys)//2;start=(0,mid,0);goal=(len(xs)-1,mid)
    labels={start:(0.,0.,None)};serial=count();queue=[(0.,next(serial),start,0.)]
    expanded=0;rejections={};winner=None;edge_attempts=0;pushes=1;peak_queue=1
    # Include lateral and forward diagonal edges; no backward progress. All methods share this graph.
    neighbours=((0,-1),(0,1),(1,-1),(1,0),(1,1))
    while queue:
        cost,_,state,elapsed=heappop(queue)
        if state not in labels or cost!=labels[state][0] or elapsed!=labels[state][1]:continue
        if state[:2]==goal:winner=state;break
        expanded+=1
        if expanded>config['graph']['max_expansions']:break
        ix,iy,_=state;a=np.array([xs[ix],ys[iy]])
        for dx,dy in neighbours:
            j,k=ix+dx,iy+dy
            if not (0<=j<len(xs) and 0<=k<len(ys)):continue
            b=np.array([xs[j],ys[k]])
            edge_attempts+=1
            try:dc,duration=edge_cost(a,b,elapsed,case,frame,env,config,dynamic)
            except CoverageError as e:
                reason=str(e);rejections[reason]=rejections.get(reason,0)+1;continue
            arrival=elapsed+duration;key=(j,k,int(np.floor(arrival/time_bin)))
            newcost=cost+dc
            if key not in labels or newcost<labels[key][0]:
                # Parent immutable node stores the full chain, avoiding overwritten-parent corruption.
                parent=(state,labels[state])
                labels[key]=(newcost,arrival,parent)
                heappush(queue,(newcost,next(serial),key,arrival))
                pushes+=1;peak_queue=max(peak_queue,len(queue))
    result=dict(status='found' if winner else ('expansion_limit' if expanded>config['graph']['max_expansions'] else 'no_path'),dynamic=bool(dynamic),spacing_requested_m=spacing,spacing_actual_m=[float(xs[1]-xs[0]),float(ys[1]-ys[0])],time_bin_s=time_bin,expanded=expanded,rejections=rejections,search_s=time.perf_counter()-started,heuristic='zero',time_policy='continuous arrival; one cheapest label per node/time bin; approximate pruning, no optimality claim',graph_policy='forward or lateral 8-neighbour subset, no backwards edges')
    if winner:
        state=winner;label=labels[state];points=[];times=[]
        result['search_cost']=label[0];result['graph_arrival_s']=label[1]
        while True:
            points.append([xs[state[0]],ys[state[1]]]);times.append(label[1])
            if label[2] is None:break
            state,label=label[2]
        result['local_path']=points[::-1];result['elapsed_path_s']=times[::-1]
        result['lonlat_path']=frame.geo(points[::-1]).tolist()
    result.update(grid_nodes=len(xs)*len(ys),time_bins=int(np.floor(case['horizon_s']/time_bin))+1,label_capacity_upper_bound=len(xs)*len(ys)*(int(np.floor(case['horizon_s']/time_bin))+1),labels_stored=len(labels),edge_attempts=edge_attempts,heap_pushes=pushes,heap_peak_entries=peak_queue)
    return result
