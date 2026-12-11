import datetime,hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
import model

def main():
    root=Path(__file__).resolve().parent
    out=root/('stabilnosc_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    out.mkdir(exist_ok=False)
    case=json.loads((root/'case.json').read_text())
    if not case.get('qualified') or not case.get('timezone_confirmed'): raise ValueError('Unqualified case')
    selection=pd.read_csv(root/'baseline_controls'/'selection.csv')
    selection=selection[selection.dt_s==1800]
    assert len(selection)==9
    print('27 symulacji: kroki 60/30/15 s. Te same sterowania; kurs co 1800 s.',flush=True)
    print('Wyniki: '+str(out),flush=True)
    env=model.Environment(); rows=[]; hashes={}
    points=np.array(case['coverage_positions'])
    for offset in range(0,72001,1800):
        env.sample_many(np.column_stack((np.full(len(points),pd.Timestamp(case['start_utc']).timestamp()+offset),points[:,1],points[:,0])))
    for _,chosen in selection.iterrows():
        s=chosen.scenario; seed=int(chosen.seed); idx=int(chosen.baseline_control_index)
        path=root/'baseline_controls'/f'controls_{s}_{seed}.npz'
        hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
        control=np.load(path)['X'][idx]
        for dt in [60,30,15]:
            model.INTEGRATION_DT=float(dt)
            r=model.simulate(control,s,case,env)
            tr=pd.DataFrame(r.pop('track'))
            # Verify that heading is held within each 1800 s control interval.
            assert (tr.dropna(subset=['control_index']).groupby('control_index').heading_rad.nunique()<=1).all()
            assert 0<=r['capped_time_fraction']<=1
            tr.to_csv(out/f'track_{s}_{seed}_{dt}.csv',index=False)
            rows.append(dict(scenario=s,seed=seed,dt_s=dt,control_index=idx,fuel=r['F'][0],time_s=r['F'][1],exposure=r['F'][2],**{k:v for k,v in r.items() if k not in ['F','G']}))
            print(f'{s} seed={seed} dt={dt}: arrived={r["feasible"]} fuel={r["F"][0]:.3f} time={r["F"][1]:.1f}s cap_time={r["capped_time_fraction"]:.1%}',flush=True)
    df=pd.DataFrame(rows); df.to_csv(out/'results.csv',index=False)
    summary=df.groupby(['dt_s','scenario']).agg(runs=('feasible','size'),arrivals=('feasible','sum'),success_rate=('feasible','mean'))
    valid=df[df.feasible].groupby(['dt_s','scenario']).agg(fuel_mean_success_only=('fuel','mean'),time_s_mean_success_only=('time_s','mean'),exposure_mean_success_only=('exposure','mean'),capped_time_fraction_mean_success_only=('capped_time_fraction','mean'))
    summary=summary.join(valid)
    summary.to_csv(out/'summary.csv')
    df[~df.feasible].to_csv(out/'failures.csv',index=False)
    changes=[]
    for (s,seed),g in df.groupby(['scenario','seed']):
        g=g.set_index('dt_s')
        for a,b in [(60,30),(30,15),(60,15)]:
            row=dict(scenario=s,seed=int(seed),from_dt=a,to_dt=b,both_arrived=bool(g.loc[a,'feasible'] and g.loc[b,'feasible']))
            for metric in ['fuel','time_s','exposure']:
                row[metric+'_change_pct']=100*(g.loc[b,metric]/g.loc[a,metric]-1) if row['both_arrived'] and g.loc[a,metric]!=0 else None
            changes.append(row)
    pd.DataFrame(changes).to_csv(out/'relative_changes.csv',index=False)
    (out/'config.json').write_text(json.dumps(dict(version=6,integration_steps_s=[60,30,15],control_interval_s=1800,heading_update_interval_s=1800,horizon_s=72000,arrival_radius_m=2000,optimization=False,summary_objectives='successful trajectories only; all attempts retained in results.csv',baseline='User v4 run 20261116_204026_285270; dt_1800 controls selected before this test',control_sha256=hashes,case=case),indent=2))
    assert len(rows)==27
    (out/'validation.json').write_text(json.dumps(dict(simulations=27,heading_held_within_control_interval=True,cap_fraction_bounds_checked=True),indent=2))
    print('\nPodsumowanie (srednie celow tylko dla dotarc):\n'+summary.to_string(),flush=True)
    print('\nGOTOWE: '+str(out/'summary.csv'),flush=True)
    print('Zmiany przy zageszczaniu kroku: '+str(out/'relative_changes.csv'),flush=True)

if __name__=='__main__': main()
