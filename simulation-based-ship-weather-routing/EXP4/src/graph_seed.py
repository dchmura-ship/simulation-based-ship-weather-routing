"""Static environmental graph A* adaptation; not the historical dynamic A*."""
import heapq,time
import numpy as np

def make_seed(sim,D,c,rng):
    t=time.perf_counter(); g=c['graph']; spacing=g['grid_m']; margin=g['margin_m']; goal=sim.goal
    low=np.minimum(0,goal)-margin; high=np.maximum(0,goal)+margin
    nx,ny=np.ceil((high-low)/spacing).astype(int)+1
    xx,yy=np.meshgrid(low[0]+np.arange(nx)*spacing,low[1]+np.arange(ny)*spacing,indexing='ij')
    lon,lat=sim.inverse.transform(xx.ravel(),yy.ravel()); e=sim.env.sample(sim.case['start_utc_s'],lon,lat,sim.scenario)
    valid=(~(e['outside']|e['land_mask_proxy']|e['missing'])).reshape(nx,ny)
    hs=e['VHM0'].reshape(nx,ny); cur=np.hypot(e['uo'],e['vo']).reshape(nx,ny)
    start=tuple(np.rint(-low/spacing).astype(int)); target=tuple(np.rint((goal-low)/spacing).astype(int))
    queue=[(0.,start)]; costs={start:0.}; parent={start:None}; expanded=0; found=False
    while queue and expanded<g['max_nodes']:
        _,node=heapq.heappop(queue); expanded+=1
        if node==target: found=True; break
        for dx,dy in [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)]:
            nxt=(node[0]+dx,node[1]+dy); ix,iy=nxt
            if not (0<=ix<nx and 0<=iy<ny) or not valid[nxt]: continue
            if dx and dy and (not valid[node[0]+dx,node[1]] or not valid[node[0],node[1]+dy]): continue
            cost=costs[node]+spacing*np.hypot(dx,dy)*(1+0.12*hs[nxt]**2+0.05*cur[nxt]**2)
            if cost<costs.get(nxt,float('inf')):
                costs[nxt]=cost; parent[nxt]=node
                heapq.heappush(queue,(cost+spacing*np.hypot(ix-target[0],iy-target[1]),nxt))
    if not found: return None,{'seconds':time.perf_counter()-t,'expanded':expanded,'environment_samples':int(nx*ny),'simulator_evals':0,'status':'no_path'}
    path=[]; node=target
    while node is not None: path.append(low+spacing*np.array(node)); node=parent[node]
    path=np.array(path[::-1]); path[0]=0; path[-1]=goal
    distances=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]; q=np.linspace(0,distances[-1],D//2+1)
    points=np.column_stack([np.interp(q,distances,path[:,j]) for j in range(2)])
    headings=np.unwrap(np.arctan2(np.diff(points[:,1]),np.diff(points[:,0])))
    block_dt=sim.p['horizon_s']/(D//2); desired_r=np.diff(np.r_[sim.heading0,headings])/block_dt
    rudder=(desired_r+sim.p['nomoto_T_s']*np.diff(np.r_[0,desired_r])/block_dt)/sim.p['nomoto_K_per_s']
    seed=np.empty(D); seed[::2]=np.clip(rudder,-sim.p['rudder_max_rad'],sim.p['rudder_max_rad']); seed[1::2]=0.65
    return seed,{'seconds':time.perf_counter()-t,'expanded':expanded,'environment_samples':int(nx*ny),'simulator_evals':0,'status':'ok','path_xy':path.tolist()}
