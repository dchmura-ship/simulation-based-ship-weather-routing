# EXP1 — scenario comparison and numerical reevaluation

**Selected evidence:** full_1, `pelny_20261116_210153_264873`; 90 completed runs and matching original hashes. The final manuscript itself was unavailable, so its numbered table/figure correspondence is not certified.

Objective: compare full weather, waves-only and currents-only routing in the original simplified reference model, and examine time-step sensitivity of stored solutions. The original NSGA-II implementation is called through pymoo; simulation and feasibility logic are in `src/model.py`, orchestration/representative selection/statistics in `src/run_full.py`, and maps in `src/plot_results.py`. No new optimizer has been written.

Full design: scenarios `full`, `waves`, `currents`; paired seeds 42–71; population 60; 40 generations; 2,400 optimizer evaluations/run; 80 control variables (40 control intervals); 72,000 s horizon; control and heading update every 1,800 s; integration step 30 s; arrival radius 2,000 m. Minimized objectives are the model fuel, time and exposure outputs. CO2 is derived. Final representative is the minimum-fuel feasible individual, or minimum endpoint distance if no feasible solution exists. Feasible nondominated fronts use HV reference [1.1,1.1,1.1] with fixed normalization recorded in `results_summary/config.json`.

The runner replays all 60 final-population members at 30 s, then reevaluates the feasible front plus representative at 15 s. This study produced 5,400 rows in the 15 s table, with zero recorded classification changes. It does not establish accuracy over all possible control sequences. Historical 60/30/15 s stability code and its model are in `analysis/historical_stability_v6`; it is a separate pre-full-series study, not silently substituted for the final model.

Installation: recorded Python 3.12.14; `python -m pip install -r EXP1/requirements.txt` from repository root in an isolated environment. The exact full-run six-library versions are in the configuration; Matplotlib 3.11.2 is the audit plotting version, not a proven historical pin.

Inputs: restore frozen `src/case.json`, `src/selected_ais.csv` and exact CMEMS files using `DATA_AVAILABILITY.md`. The input manifest hashes are retained. The final case-selection script and broader final analysis package are not located.

Full execution (not performed): from `EXP1/src`, `python run_full.py`. This launches the entire 216,000-evaluation campaign and creates `pelny_<timestamp>/` with run checkpoints, results, summary, verification, tests and route map. Do not use `--resume` on original historical results after source/path/environment changes. `--smoke` also runs optimization, so it was not used here.

Lightweight verification: repository static validator. Saved-statistics reproduction: `python EXP1/analysis/reproduce_statistics.py` from repository root. It regenerates and checks Friedman and within-metric Holm-adjusted Wilcoxon tables from unrounded original JSON. The default CSV parse can alter a near-tie-sensitive p-value; see audit. Trajectory maps require `python plot_results.py case.json <restored-run-directory>` from `src`, plus raw environmental and AIS inputs; they were not regenerated here.

Expected outputs include `results.csv/json`, `summary.csv`, `friedman.csv`, `wilcoxon_holm.csv`, `verification_15s.csv`, `front_30s.csv`, `front_15s_replayed.csv` and route comparison. Statistics use seeds paired across scenarios; raw objectives use the common feasible subset. Holm covers three scenario pairs per metric, not every metric jointly. Report the conditional sample sizes.

Compute requirements: Windows is required by the original lock implementation; NumPy/SciPy/pymoo and NetCDF support are needed. The complete computation is substantially more expensive than the saved-table checks. No new runtime extrapolation is supplied. Numerical consistency does not calibrate hydrodynamics or physical fuel use, and missing chart/bathymetry inputs preclude navigation-safety claims.
