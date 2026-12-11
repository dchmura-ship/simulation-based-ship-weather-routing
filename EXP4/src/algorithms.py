import time
from collections import Counter
import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
from common import peak_ram_mb
from graph_seed import make_seed

def nondominated(F,G):
    ix=np.flatnonzero(np.asarray(G).ravel()<=0)
    return ix[NonDominatedSorting().do(F[ix],only_non_dominated_front=True)] if len(ix) else ix
def crowd(F):
    n=len(F); d=np.zeros(n)
    if n<=2: return np.full(n,np.inf)
    for j in range(F.shape[1]):
        idx=np.argsort(F[:,j],kind='stable'); span=np.ptp(F[:,j]); d[idx[[0,-1]]]=np.inf
        if span>0: d[idx[1:-1]]+=(F[idx[2:],j]-F[idx[:-2],j])/span
    return d
def select(F,G,n):
    feasible=np.flatnonzero(G.ravel()<=0); chosen=[]
    if len(feasible):
        for front in NonDominatedSorting().do(F[feasible]):
            ix=feasible[front]; remaining=n-len(chosen)
            if len(ix)>remaining: ix=ix[np.argsort(-crowd(F[ix]),kind='stable')[:remaining]]
            chosen.extend(ix.tolist())
            if len(chosen)>=n: break
    infeasible=np.flatnonzero(G.ravel()>0)
    chosen.extend(infeasible[np.argsort(G[infeasible,0],kind='stable')[:max(0,n-len(chosen))]].tolist())
    return np.array(chosen,dtype=int)

class Ledger:
    def __init__(self,sim,budget,checkpoint):
        self.sim=sim; self.budget=budget; self.checkpoint=checkpoint; self.n=0; self.start=time.perf_counter(); self.history=[]; self.records=[]; self.X=[]; self.F=[]; self.G=[]; self.callback_seconds=0.
        self.front_indices=np.empty(0,dtype=int); self.front_f=np.empty((0,2)); self.feasible_count=0; self.min_distance=float('inf')
    def evaluate(self,X):
        if self.n+len(X)>self.budget: raise RuntimeError('Evaluation budget exceeded')
        fs=[]; gs=[]
        offset=0
        while offset<len(X):
            size=min(len(X)-offset,self.checkpoint-self.n%self.checkpoint)
            sub=X[offset:offset+size]; offset+=size; F,G,rows=self.sim.evaluate(sub)
            self.n+=len(sub); self.records.extend(rows); self.X.extend(sub.tolist()); self.F.extend(F.tolist()); self.G.extend(G.tolist()); fs.append(F); gs.append(G)
            begin=time.perf_counter()
            new_feasible=np.flatnonzero(G.ravel()<=0)
            combined=np.vstack([self.front_f,F[new_feasible]])
            combined_indices=np.r_[self.front_indices,self.n-len(sub)+new_feasible]
            if len(combined):
                keep=nondominated(combined,np.zeros((len(combined),1)))
                self.front_indices=combined_indices[keep]; self.front_f=combined[keep]
            self.feasible_count+=len(new_feasible)
            self.min_distance=min(self.min_distance,min(r['distance_m'] for r in rows))
            self.history.append({'evaluations':self.n,'seconds':time.perf_counter()-self.start,'front':self.front_f.tolist(),'feasible_fraction':float(self.feasible_count/self.n),'min_distance_m':self.min_distance})
            self.callback_seconds+=time.perf_counter()-begin
        return np.vstack(fs),np.vstack(gs)

def run(sim,method,D,budget,pop,seed,c,elite_ratio=None):
    started=time.perf_counter(); rng=np.random.default_rng(seed); p=c['simulation']; opt=c['optimization']; ratio=elite_ratio or opt['elite_ratio']
    lo=np.tile([-p['rudder_max_rad'],p['power_min']],D//2); hi=np.tile([p['rudder_max_rad'],p['power_max']],D//2)
    ledger=Ledger(sim,budget,opt['checkpoint_evals']); telemetry=[]; model_seconds=0.; graph={'seconds':0.,'simulator_evals':0,'status':'not_used'}
    if method in ['NSGA2','ASTAR_STATIC_NSGA2']:
        class RoutingProblem(Problem):
            def __init__(self): super().__init__(n_var=D,n_obj=2,n_ieq_constr=1,xl=lo,xu=hi)
            def _evaluate(self,X,out,*args,**kwargs): out['F'],out['G']=ledger.evaluate(X)
        sampling=rng.uniform(lo,hi,size=(pop,D))
        if method=='ASTAR_STATIC_NSGA2':
            s,graph=make_seed(sim,D,c,rng)
            if s is not None:
                n=max(1,int(pop*c['graph']['seed_fraction'])); sampling[:n]=np.clip(s+rng.normal(0,c['graph']['noise_sd'],(n,D)),lo,hi); sampling[0]=s
            else:
                raise RuntimeError('A* path unavailable: seeded method cannot silently become standard NSGA2')
        algorithm=NSGA2(pop_size=pop,sampling=sampling)
        algorithm.setup(RoutingProblem(),termination=('n_eval',budget),seed=seed,verbose=False)
        while ledger.n<budget:
            if ledger.n: algorithm.n_offsprings=min(pop,budget-ledger.n)
            algorithm.next()
    else:
        X=rng.uniform(lo,hi,size=(min(pop,budget),D)); archive=None
        while ledger.n<budget:
            F,G=ledger.evaluate(X)
            if method=='RANDOM': X=rng.uniform(lo,hi,size=(min(pop,budget-ledger.n),D)); continue
            if not method.startswith('MOEDA'): raise ValueError(method)
            if ledger.n>=budget: break
            t=time.perf_counter(); elite_idx=select(F,G,max(2,int(len(X)*ratio))); elite=X[elite_idx]
            if method!='MOEDA_NOARCHIVE':
                ax,af,ag=(X,F,G) if archive is None else (np.vstack([archive[0],X]),np.vstack([archive[1],F]),np.vstack([archive[2],G]))
                keep=select(af,ag,min(len(ax),opt['archive_size'])); archive=(ax[keep],af[keep],ag[keep]); take=min(len(keep),max(1,len(elite_idx)//3)); elite=np.vstack([elite,archive[0][:take]])
            count=min(pop,budget-ledger.n); centers=elite[rng.choice(len(elite),min(opt['clusters'],len(elite)),replace=False)]
            labels=np.argmin(np.linalg.norm(elite[:,None,:]-centers[None,:,:],axis=2),axis=1)
            samples=[]; sizes=[]; ranks=[]; fallbacks=0; conditions=[]
            allocation=np.full(len(centers),count//len(centers)); allocation[:count%len(centers)]+=1
            for k,num in enumerate(allocation):
                cluster=elite[labels==k]; sizes.append(len(cluster))
                if not len(cluster): cluster=elite
                mu=cluster.mean(axis=0)
                if method=='MOEDA_DIAG':
                    variance=np.var(cluster,axis=0,ddof=1) if len(cluster)>1 else np.full(D,0.01)
                    variance=(1-opt['regularization'])*variance+opt['regularization']*max(variance.mean(),1e-6)+1e-6
                    part=rng.normal(mu,np.sqrt(variance),size=(num,D)); ranks.append(min(len(cluster)-1,D)); conditions.append(float(variance.max()/variance.min()))
                else:
                    cov=np.cov(cluster.T) if len(cluster)>1 else np.eye(D)*0.01
                    scale=max(float(np.trace(cov)/D),1e-6); cov=(1-opt['regularization'])*cov+opt['regularization']*scale*np.eye(D)+1e-6*np.eye(D)
                    try:
                        L=np.linalg.cholesky(cov); part=mu+rng.standard_normal((num,D))@L.T
                        # Bounds from diagonal are cheap; exact condition number intentionally excluded from timed model.
                        conditions.append(float(np.max(np.diag(L))/np.min(np.diag(L))))
                    except np.linalg.LinAlgError:
                        fallbacks+=1; part=rng.normal(mu,0.05,size=(num,D)); conditions.append(None)
                    ranks.append(min(len(cluster)-1,D))
                samples.append(part)
            sampled=np.clip(np.vstack(samples),lo,hi)
            if method!='MOEDA_NOELITE':
                keep=min(count,max(1,pop//10),len(elite_idx)); sampled[:keep]=X[elite_idx[:keep]]
            X=sampled; duration=time.perf_counter()-t; model_seconds+=duration
            telemetry.append({'evals':ledger.n,'D':D,'elite_count':len(elite),'elite_ratio_to_D':len(elite)/D,'cluster_sizes':sizes,'rank_upper_bounds':ranks,'underdetermined_clusters':sum(n<=D for n in sizes),'regularization':opt['regularization'],'cholesky_diagonal_ratio_or_variance_ratio':conditions,'fallbacks':fallbacks,'seconds':duration})
    F=np.array(ledger.F); G=np.array(ledger.G); ix=nondominated(F,G)
    result={'evaluations':ledger.n,'counts':{'optimization':ledger.n,'graph':graph['simulator_evals'],'callback':0,'indicators':0,'final_ranking':0,'route_export':0},'total_seconds':time.perf_counter()-started,'simulator_seconds':sim.seconds,'model_seconds':model_seconds,'callback_seconds':ledger.callback_seconds,'indicator_seconds':0.,'final_evaluation_seconds':0.,'peak_process_ram_mb':peak_ram_mb(),'history':ledger.history,'front':F[ix].tolist(),'front_indices':ix.tolist(),'X':ledger.X,'F':ledger.F,'G':ledger.G,'metrics':ledger.records,'telemetry':telemetry,'graph':graph,'reasons':dict(Counter(r['reason'] for r in ledger.records)),'candidate_feasibility':float(np.mean(G<=0))}
    return result
