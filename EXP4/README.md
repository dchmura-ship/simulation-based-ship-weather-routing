# EXP4 — large-scale probabilistic and evolutionary search

**Selected result:** `2d0b83f090a81614ed21577b50d6533007bdb1aa957fd0056f5307397c7fbde4`, `full_w6`. Source/configuration hashes match the saved supplementary provenance. Count-checked: 32,460 runs, 389,520,000 optimizer evaluations and 4,881,000 saved checkpoint rows.

Objective: compare original MOEDA, NSGA-II, random search and static-A*-initialized NSGA-II, with probabilistic-model ablations, dimensional scaling and parameter sensitivity on AIS-derived Baltic cases. `src/algorithms.py` preserves model fitting/updating, sampling, archive and selection logic; `simulator.py` preserves the reference trajectory model; `graph_seed.py` preserves graph initialization. Checkpoint encoding is lossless in `result_codec.py`; no new optimizer has been substituted.

Configuration: 12 cases, 7 vessels, 3 forcing scenarios (`full`, `waves`, `currents`); base seed 20261121; task seeds derived by the original digest of base seed/case/scenario/restart. Main stage D=80, population 80, 12,000 evaluations, 30 restarts. Scaling dimensions [20,40,80,120,160] adds MOEDA_DIAG. Ablations include diagonal covariance, no elitism and no archive. Sensitivity covers populations [40,80,120], elite ratios [0.15,0.25,0.35], budgets [6000,12000,18000], Nomoto T [45,90,180] and K [0.005,0.01,0.02]. Keep all settings in `src/config.json`; a nominal base budget does not replace sensitivity budgets.

Stages: main 4,320; scaling 27,000; ablation 240; five sensitivity groups of 180 each. The model uses a 7,200 s horizon, 30 s step and 2,000 m arrival radius. Objectives are fuel and exposure proxies; derived energy/CO2 remain uncalibrated. ERA5 wind is characterization-only in this implementation. HV/IGD+ use frozen pooled feasible reference fronts per defined group; empty-front HV=0 and IGD+ is undefined. Physical-model variants have separate normalization. Do not compare indicators across incompatible reference groups.

Installation: Python 3.14.7 and original `requirements-lock.txt`; `python -m pip install -r EXP4/requirements-lock.txt` in a dedicated environment. The historical SciPy 1.18.1 pin matters because the source uses a private interpolation method. The available host blocks netCDF4 DLL loading; simulator/data-preparation imports remain unverified. Windows is the tested historical platform, not a promise of portability to every OS.

Full reproduction requires exact licensed external inputs and cases (`DATA_AVAILABILITY.md`). From `EXP4/src`:

```powershell
python experiment.py prepare
python experiment.py plan
python experiment.py full --workers 1
# Alternative parallel execution; do not run both as duplicate studies:
python experiment.py full --workers 6
```

These commands were **not executed**. Preparation is expensive; historical raw AIS scanning involved approximately 108 million rows. The saved measured six-worker execute interval is about 79.6 hours, excluding earlier preparation and later reporting. Hardware at the historical run was not reliably captured. Per-process peak memory is not total simultaneous memory; avoid summing overlapping timers. Worker counts 1–6 are supported by the original code.

Full output: `src/results/<new-identity>/full_wN/*.json.gz`, plan and invocation timing, with original checkpoint, feasibility, Pareto, model-update and representative records. Path/config changes produce a new identity. Do not copy historical files into a new identity or bypass original resume validation.

Saved-output reproduction, from repository root:

```powershell
python EXP4/tests/check_indicators.py
python EXP4/visualization/rebuild_saved_report.py
```

The latter checks packaged audit hashes and count/budget consistency, then rebuilds all 32,460-record summary statistics, vessel bootstrap intervals, paired HV tests and 13 PNG/PDF figures under `results_summary/rebuilt_report/`. It does not run the simulator, nor does it recalculate all checkpoint HV/IGD+ values. Inference averages restarts within cases then cases within vessels; the vessel is the inference unit (n=7). Main and scaling D=80 share seeds and must not be treated as independent replication.

`analysis/exp4_supplementary.py` is the original supplementary postprocessor with relocated paths; it includes extraction, reference-front construction, HV/IGD+, bootstrap/statistics, consistency checks and packaging. Complete execution requires original raw ledgers, restored manifest, compatible identity and all processing shards. The compact package intentionally omits large ledgers; no complete regeneration claim is made. Original checks under `src/audit_full` include full result checks and trajectory replay; replay scripts invoke simulations and were not rerun.

The original historical audit reports 223 exact trajectory replay checks. This audit independently counted records and reproduced summary analyses, but did not repeat those simulations. All-method failures remain in the data. Numerical consistency is not real-vessel calibration, operational safety validation or proof of general MOEDA superiority.
