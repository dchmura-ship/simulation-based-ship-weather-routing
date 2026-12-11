"""Pymoo standard NSGA-II; parents retain evaluations; exactly equal real call budgets."""
import time
from collections import Counter
import numpy as np
from pymoo.core.problem import ElementwiseProblem
from pymoo.core.callback import Callback
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.optimize import minimize
from pymoo.indicators.hv import HV
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
from .model import simulate,bounds,scales
from .resources import measured

def key(x):return np.asarray(x,dtype=np.float64).tobytes()

@measured
def run(case,env,config,seed,seed_genome,seeded,population,budget,progress=None):
    lo,hi=bounds(config,case);rng=np.random.default_rng(seed)
    X=rng.uniform(lo,hi,(population,len(lo)))
    common_hash=__import__('hashlib').sha256(X.tobytes()).hexdigest()
    fallback=bool(seeded and seed_genome is None)
    if seeded and seed_genome is not None:X[0]=seed_genome
    calls=0;results={};reasons=Counter();ledger=[];scale=scales(case,config);history=[]
    started=time.perf_counter()
    class Problem(ElementwiseProblem):
        def __init__(self):super().__init__(n_var=len(lo),n_obj=3,n_ieq_constr=1,xl=lo,xu=hi)
        def _evaluate(self,x,out,*args,**kwargs):
            nonlocal calls
            if calls>=budget:raise RuntimeError('Simulator budget exceeded')
            # Each proposed child is counted even if numerically duplicated. Unchanged parents
            # are never re-evaluated by NSGA-II survival. This avoids cache/termination ambiguity.
            if progress and calls%10==0:progress(calls+1,calls)
            r=simulate(x,case,env,config);calls+=1;results[key(x)]=r;reasons[r['reason']]+=1
            if progress and calls==budget:progress(calls,calls)
            out['F']=r['F'];out['G']=[r['G']]
            ledger.append(dict(evaluation=calls,F=r['F'],G=r['G'],feasible=r['feasible'],reason=r['reason'],final_error_m=r['final_error_m']))
    class History(Callback):
        def notify(self,algorithm):
            f=algorithm.pop.get('F');g=algorithm.pop.get('G').reshape(-1);valid=f[g<=0]
            hv=float(HV(ref_point=np.array(config['analysis']['hv_reference']))(valid/scale)) if len(valid) else 0.
            history.append(dict(generation=int(algorithm.n_gen),evaluations=calls,elapsed_s=time.perf_counter()-started,hv=hv,feasible_count=int(len(valid)),population_size=len(f),best_weighted_feasible=float(np.min((valid/scale)@np.array(config['analysis']['weights']))) if len(valid) else None,min_violation=float(g.min()),best_feasible_fuel_kg=float(valid[:,0].min()) if len(valid) else None))
    opt=config['optimization']
    algo=NSGA2(pop_size=population,n_offsprings=population,sampling=X,crossover=SBX(prob=opt['sbx_probability'],eta=opt['sbx_eta']),mutation=PM(eta=opt['mutation_eta']),eliminate_duplicates=False)
    # Default standard constrained tournament + rank/crowding survival in pymoo.
    result=minimize(Problem(),algo,('n_gen',budget//population),seed=seed,verbose=False,callback=History())
    runtime=time.perf_counter()-started
    if calls!=budget or int(result.algorithm.evaluator.n_eval)!=budget:raise AssertionError('Actual simulator calls disagree with budget/evaluator')
    individuals=result.pop.get('X');evaluated=[results[key(x)] for x in individuals]
    valid=np.array([r['F'] for r in evaluated if r['feasible']],float).reshape(-1,3)
    front=valid[NonDominatedSorting().do(valid,only_non_dominated_front=True)] if len(valid) else valid
    hv=float(HV(ref_point=np.array(config['analysis']['hv_reference']))(front/scale)) if len(front) else 0.
    weights=config['analysis']['weights']
    rank=lambda i:(not evaluated[i]['feasible'],float(np.dot(weights,np.array(evaluated[i]['F'])/scale)) if evaluated[i]['feasible'] else evaluated[i]['G'],evaluated[i]['final_error_m'],i)
    best=min(range(len(individuals)),key=rank)
    return dict(seed=seed,seeded=bool(seeded),fallback=fallback,initial_population_common_sha256=common_hash,initial_seed_present=bool(seeded and seed_genome is not None),actual_simulator_calls=calls,optimizer_s=runtime,successful_run=bool(len(front)),hv=hv,front=front.tolist(),best=evaluated[best],best_genome=individuals[best].tolist(),final_population=individuals.tolist(),final_F=[r['F'] for r in evaluated],final_G=[r['G'] for r in evaluated],failure_counts=dict(reasons),ledger=ledger,convergence=history,normalization=scale.tolist(),hv_reference=config['analysis']['hv_reference'],normalization_exceeded=bool(len(front) and np.any(front/scale>1)),seed_initial_evaluation=ledger[0] if seeded and seed_genome is not None else None)
