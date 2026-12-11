"""Three methods, identical simulation budget including seed construction.

NSGA-II uses nondominated sorting, crowding, tournament selection, SBX and
polynomial mutation. ACO uses factorized pheromone tables over rudder/power.
"""
import math,time
import numpy as np
from numba import njit
from common import rng,digest
from model import simulate

METRICS=['fuel_kg','time_s','exposure_s']
METHODS=['random_nsga2','aco','seeded_nsga2']

@njit(cache=True)
def nondominated_mask(f):
    keep=np.ones(len(f),np.bool_)
    for i in range(len(f)):
        for j in range(len(f)):
            if i==j:continue
            if f[j,0]<=f[i,0] and f[j,1]<=f[i,1] and f[j,2]<=f[i,2] and (f[j,0]<f[i,0] or f[j,1]<f[i,1] or f[j,2]<f[i,2]):
                keep[i]=False;break
    return keep

def objectives(result): return np.array([result[k] for k in METRICS],float)
def violation(r,radius):
    if r['success']: return 0.
    # Feasibility first, with terminal miss driving search, no low-fuel reward for failure.
    return 1+max(r['min_distance_m']-radius,0)/1000+(0 if r['reason']=='horizon' else 1000)
def rank_crowd(results,config):
    f=np.array([objectives(x) for x in results]); cv=np.array([violation(x,config['simulation']['goal_radius_m']) for x in results]); n=len(f)
    dom=(cv[:,None]<cv[None,:])|((cv[:,None]==cv[None,:])&(np.all(f[:,None,:]<=f[None,:,:],axis=2))&np.any(f[:,None,:]<f[None,:,:],axis=2))
    np.fill_diagonal(dom,False); counts=dom.sum(axis=0); ranks=np.zeros(n,int); crowd=np.zeros(n); front=np.flatnonzero(counts==0); rank=0
    while len(front):
        ranks[front]=rank
        if len(front)<=2: crowd[front]=np.inf
        else:
            for j in range(3):
                order=front[np.argsort(f[front,j],kind='stable')]; span=f[order[-1],j]-f[order[0],j]
                if span>0:
                    crowd[order[[0,-1]]]=np.inf; crowd[order[1:-1]]+=(f[order[2:],j]-f[order[:-2],j])/span
        counts-=dom[front].sum(axis=0);counts[front]=-1;front=np.flatnonzero(counts==0);rank+=1
    return ranks,crowd

def hv3_reference(points,ref):
    points=np.asarray(points,float).reshape(-1,3); ref=np.asarray(ref,float)
    p=points[np.all(points<ref,axis=1)]
    if not len(p): return 0.
    xs=np.unique(np.r_[p[:,0],ref[0]]); volume=0.
    for x,xnext in zip(xs[:-1],xs[1:]):
        yz=p[p[:,0]<=x,1:]; ys=np.unique(np.r_[yz[:,0],ref[1]]); area=0.
        for y,ynext in zip(ys[:-1],ys[1:]): area+=(ynext-y)*(ref[2]-yz[yz[:,0]<=y,1].min())
        volume+=(xnext-x)*area
    return float(volume)

@njit(cache=True)
def _hv3_sweep(p,ref):
    if len(p)==0:return 0.
    xs=np.sort(p[:,0]);order=np.argsort(p[:,1]);volume=0.
    for i in range(len(xs)):
        width=(xs[i+1] if i+1<len(xs) else ref[0])-xs[i]
        if width<=0:continue
        best=ref[2];previous=0.;area=0.
        for j in order:
            if p[j,0]<=xs[i]:
                area+=(p[j,1]-previous)*(ref[2]-best)
                previous=p[j,1];best=min(best,p[j,2])
        area+=(ref[1]-previous)*(ref[2]-best);volume+=width*area
    return volume

def hv3(points,ref):
    p=np.asarray(points,float).reshape(-1,3);ref=np.asarray(ref,float)
    return float(_hv3_sweep(p[np.all(p<ref,axis=1)],ref))

def representatives(xs,rs,config,method):
    scale=np.array(config['analysis']['normalization']); ids=[i for i,r in enumerate(rs) if r['success']]
    if not ids: return {}
    if method=='aco':
        best=min(ids,key=lambda i:(float((objectives(rs[i])/scale).mean()),digest(xs[i])))
        return {k:best for k in config['analysis']['weights']}
    return {name:min(ids,key=lambda i:(float(np.dot(objectives(rs[i])/scale,w)),digest(xs[i]))) for name,w in config['analysis']['weights'].items()}

def offspring(x,results,random,config,count):
    n,d=x.shape;rank,crowd=rank_crowd(results,config)
    def tournament():
        a,b=random.integers(n,size=2);return a if (rank[a],-crowd[a],a)<(rank[b],-crowd[b],b) else b
    out=[];eta=15.;etam=20.
    while len(out)<count:
        a=x[tournament()].copy(); b=x[tournament()].copy()
        # Bounded SBX (Deb), then polynomial mutation on [0,1].
        for j in np.flatnonzero((random.random(d)<.5)&(np.abs(a-b)>1e-14)):
            lo,hi=sorted([a[j],b[j]]);u=random.random()
            beta=1+2*lo/(hi-lo);alpha=2-beta**(-(eta+1));bq=(u*alpha)**(1/(eta+1)) if u<=1/alpha else (1/(2-u*alpha))**(1/(eta+1))
            c1=.5*((lo+hi)-bq*(hi-lo))
            beta=1+2*(1-hi)/(hi-lo);alpha=2-beta**(-(eta+1));bq=(u*alpha)**(1/(eta+1)) if u<=1/alpha else (1/(2-u*alpha))**(1/(eta+1))
            c2=.5*((lo+hi)+bq*(hi-lo)); a[j],b[j]=(c1,c2) if random.random()<.5 else (c2,c1)
        for c in [a,b]:
            for j in np.flatnonzero(random.random(d)<1/d):
                u=random.random();v=c[j]
                dq=(2*u+(1-2*u)*(1-v)**(etam+1))**(1/(etam+1))-1 if u<.5 else 1-(2*(1-u)+2*(u-.5)*v**(etam+1))**(1/(etam+1))
                c[j]+=dq
            out.append(np.clip(c,0,1))
    return np.asarray(out[:count])

def optimize(method,case,env,config,budget,restart,namespace='optimization',logger=None,heartbeat=None):
    random=rng(namespace,case['case_id'],restart,method); opt=config['optimization']; pop=opt['population']; N=math.ceil(case['horizon_s']/config['simulation']['hold_s']); limit=np.deg2rad(config['model']['rudder_limit_deg'])
    allx=[];allr=[];history=[];calls=0;elapsed=0; phases={}
    def decode(x):
        z=x.reshape(-1,N,2).copy();z[:,:,0]=(2*z[:,:,0]-1)*limit;return z
    def evaluate(x,phase):
        nonlocal calls,elapsed
        begin=time.perf_counter(); res,_=simulate(decode(x),case,env,config); seconds=time.perf_counter()-begin
        phases[phase]=phases.get(phase,0)+len(x);elapsed+=seconds
        for xx,rr in zip(x,res):
            calls+=1; allx.append(xx.copy());allr.append(rr)
            if logger: logger({'evaluation':calls,'phase':phase,'controls':decode(xx[None])[0].tolist(),'result':rr,'batch_s_per_evaluation':seconds/len(x),'cache_hit':False})
        history.append({'evaluations':calls,'simulation_s':elapsed,'feasible_seen':sum(r['success'] for r in allr),'min_distance_m':min(r['min_distance_m'] for r in allr)})
        feasible=[objectives(r)/config['analysis']['normalization'] for r in allr if r['success']]
        history[-1]['best_balanced_score']=min([float(np.mean(f)) for f in feasible],default=None)
        if heartbeat: heartbeat(calls)
        return res
    grids=[(np.asarray(opt['aco_rudder_deg'])/config['model']['rudder_limit_deg']+1)/2,np.asarray(opt['aco_power'])]
    def aco(count):
        tables=[np.ones((N,len(g))) for g in grids];done=0;best=None;bestkey=None
        while done<count:
            size=min(pop,count-done); choices=[]
            for j,g in enumerate(grids):
                prob=tables[j]/tables[j].sum(axis=1,keepdims=True)
                choices.append(np.array([random.choice(len(g),size=size,p=pr) for pr in prob]).T)
            xx=np.empty((size,N,2))
            for j,g in enumerate(grids): xx[:,:,j]=g[choices[j]]
            xx=xx.reshape(size,-1); rr=evaluate(xx,'aco_seed' if method=='seeded_nsga2' else 'aco')
            keys=[(violation(r,config['simulation']['goal_radius_m']),float(np.mean(objectives(r)/config['analysis']['normalization'])),digest(x)) for x,r in zip(xx,rr)]
            elite=sorted(range(size),key=lambda i:keys[i])[:max(1,size//5)]
            for j,table in enumerate(tables):
                table*=1-opt['aco_evaporation']; table+=.01
                for rank,i in enumerate(elite): table[np.arange(N),choices[j][i]]+=1/(rank+1)
            i=min(range(size),key=lambda i:keys[i])
            if bestkey is None or keys[i]<bestkey: bestkey=keys[i];best=xx[i].copy()
            done+=size
        return best
    if method=='aco': aco(budget)
    else:
        if method=='seeded_nsga2':
            seed=aco(min(budget-pop,max(pop,int(budget*opt['seed_fraction']))))
            x=np.clip(seed+random.normal(0,opt['seed_sigma'],(min(pop,budget-calls),2*N)),0,1);x[0]=seed
        else: x=random.uniform(0,1,(min(pop,budget),2*N))
        rr=evaluate(x,'nsga2')
        while calls<budget:
            child=offspring(x,rr,random,config,min(pop,budget-calls));cr=evaluate(child,'nsga2')
            xx=np.concatenate([x,child]);rr=rr+cr; rank,crowd=rank_crowd(rr,config)
            take=sorted(range(len(xx)),key=lambda i:(rank[i],-crowd[i],i))[:pop]
            x=xx[take];rr=[rr[i] for i in take]
    assert calls==budget
    archive_start=phases.get('aco_seed',0) if method=='seeded_nsga2' else 0
    # ACO supplies one seed, not an unadvertised extra Pareto archive. The seed
    # is reevaluated in the NSGA-II initial population, within the paid budget.
    ids=[i for i in range(archive_start,len(allr)) if allr[i]['success']]
    if method!='aco' and ids:
        keep=nondominated_mask(np.array([objectives(allr[i]) for i in ids]));ids=[i for i,k in zip(ids,keep) if k]
    if method=='aco' and ids:
        ids=[min(ids,key=lambda i:(float(np.mean(objectives(allr[i])/config['analysis']['normalization'])),digest(allx[i])))]
    xs=decode(np.asarray([allx[i] for i in ids]).reshape(-1,2*N));rs=[allr[i] for i in ids]
    # A fallback is explicitly marked infeasible; never claimed as a representative.
    fallback=min(range(len(allr)),key=lambda i:(violation(allr[i],config['simulation']['goal_radius_m']),digest(allx[i])))
    return dict(method=method,controls=xs.tolist(),results=rs,representatives=representatives(xs,rs,config,method),fallback_controls=decode(np.asarray(allx[fallback])[None])[0].tolist(),fallback_result=allr[fallback],history=history,calls=calls,phase_calls=phases,simulation_s=elapsed,hv=hv3([objectives(r)/config['analysis']['normalization'] for r in rs],config['analysis']['hv_reference']) if method!='aco' else None)
