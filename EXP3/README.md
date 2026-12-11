# EXP3 — final controlspace v3

## Objective and original method

Compare random-initialized NSGA-II, scalar ACO and ACO-seeded NSGA-II for frozen rudder/shaft-power sequences under a common reference-vessel model and environmental sensitivity protocol. Source modules `optimize.py`, `model.py`, `kernel.py` and `environment.py` preserve the original algorithms, model updates, numerical solver and forcing. No algorithm was replaced.

Final design: 30 cases × 10 restarts (0–9) × 3 methods = 900 runs. Each method receives 8,192 evaluations; the hybrid allocates 2,048 to ACO and 6,144 to NSGA-II. Population 32. Original SHA-256 namespace/key seed generation remains in `common.py`. Control hold 900 s; integration step cap 30 s; verification cap 15 s; Dormand–Prince 5(4), rtol 1e-8 and componentwise atol exactly as recorded. Currents and reference wave resistance affect motion; wind is contextual only. Fuel, elapsed time and exposure are minimized. Model fuel is not calibrated operational consumption.

Nominal solutions and representative rules are frozen before test Monte Carlo. Low/medium/high synthetic perturbation levels have 100 scenarios each; zero is a deterministic check. Four preference labels do not imply four independent scalar ACO optimizations. Analysis averages paired scenario differences within restart, then within case. The 36 balanced-preference tests retain original bootstrap, sign-flip and Holm procedures, date-cluster sensitivity and conditional-common-feasibility cost comparisons. Nominal HV is not computed from Monte Carlo clouds.

## Installation and full reproduction

Use the historical Python/package versions in `results_summary/provenance.json` and `requirements-lock.txt`. Create an isolated environment, then `python -m pip install -r EXP3/requirements.txt` from repository root. Full clean-environment installation and simulator imports were not verified during this preparation.

External AIS/CMEMS/ERA5 inputs and original prepared cases must be restored as described in `DATA_AVAILABILITY.md`. From `EXP3/src`, original commands are `python main.py audit`, `python main.py test`, `python main.py design`, `python main.py pilot`, `python assess.py <pilot-directory>`, and finally `python main.py full` only after genuine validation. These commands can execute simulations and were NOT run during packaging. The historical readiness file is evidence under `docs/provenance/EXP3/`, not a new-machine approval. Never weaken or bypass fingerprint/readiness checks.

Full output is a `runs/full/` checkpoint database, per-evaluation journals, Monte Carlo/diagnostic tables, fronts, convergence and representative plots. These large raw outputs remain in the original author directory. This source archive includes compact summaries only. Changed paths/source identities prevent legitimate historical resume; do not copy old checkpoints into a changed run identity.

## Lightweight verification and saved analysis

From repository root, run `python tools/validate_repository.py` and `python EXP3/analysis/check_saved_statistics.py`. The latter reproduces one saved arrival-success inference with original functions and verifies all 36 Holm corrections. It is not a full regeneration of every table. The full statistical and plotting implementations remain in `src/analysis_stats.py` and `src/reporting.py`. The original `main.py report` command intentionally rejects standalone reporting; do not run full/resume merely to regenerate figures.

Saved overview figures are under `results_summary/figures/`; original individual map/control/trajectory outputs and large raw tables are excluded for compactness. Full figure/table regeneration requires restoring the original result database and, for maps, external forcing/cases. The final manuscript was not supplied, so figure/table numbers are not certified.

## Verified counts and limitations

Optimization: 900 tasks, 7,372,800 evaluations. Monte Carlo: 698,621 tasks but 698,320 actual simulator calls. Diagnostics: 2,320 tasks, 32,480 simulator calls. Total: 8,103,600 calls. All 2,320 saved convergence checks report passing; they were not re-simulated here. Recorded active wall time is about 21.65 h with four compiled-engine workers, sampled peak RSS about 4,780 MiB; these are historical measurements, not guaranteed resource requirements.

Full numerical/physical reproduction, real-vessel calibration, navigation safety and forecast-error validity remain unverified. Licensing, dataset redistribution and final citation authors require confirmation.
