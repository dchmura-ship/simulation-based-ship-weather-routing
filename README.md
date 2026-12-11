# Simulation-Based Multiobjective Optimization for Ship Weather Routing

Reproducibility preparation for submission to *Simulation Modelling Practice and Theory* (Elsevier).

**Status: audited review draft; not yet approved for public release.** All four final experiment versions are now identified, including the author-supplied EXP3 controlspace v3. The final manuscript and release approvals remain outstanding. No optimization or trajectory simulation was run during preparation.

## Start here

1. Read `REPOSITORY_AUDIT.md`, `MISSING_FILES.md`, and `VALIDATION_REPORT.md`.
2. Read the experiment-specific README and install that experiment's dependencies in a separate environment.
3. Use lightweight checks or saved-result reanalysis before considering a full rerun.

```powershell
python tools/validate_repository.py
python EXP1/analysis/reproduce_statistics.py
python EXP2/analysis/reproduce_statistics.py
python EXP3/analysis/check_saved_statistics.py
python EXP4/tests/check_indicators.py
python EXP4/visualization/rebuild_saved_report.py
```

The first command requires only Python's standard library. Other commands require the documented scientific packages. They do not execute optimizers or trajectory simulators. EXP4's saved-result report rebuilds 13 figures and the corresponding summary statistics from all 32,460 audited records. It does not rebuild every supplementary figure or trajectory map.

## Evidence and coverage

| Experiment | Located version | Verified optimization runs | Optimization evaluations | Status |
|---|---|---:|---:|---|
| EXP1 | `experiment1_full`, full_1 | 90 | 216,000 | Source hashes match recorded full-series configuration |
| EXP2 | `exp2_baltic_v2` | 600 | 360,000 | Source hashes match completed-run provenance |
| EXP3 | `exp3_controlspace_v3` | 900 | 7,372,800 | 57 provenance files and 701,843 checkpoint payload hashes verified |
| EXP4 | `exp4_ais_v2`, `2d0b83f090a8` | 32,460 | 389,520,000 | Source hashes, saved-file count, derived metadata and checkpoint rows agree |

The four experiments total **34,050 optimization runs and 397,468,800 optimization evaluations**. The preliminary 33,990-run claim is 60 runs too low. These evaluation totals exclude additional Monte Carlo, diagnostics and reevaluation calls. See `COUNT_RECONCILIATION.md`.

## Layout

Each experiment has `src`, `configs`, `cases`, `analysis`, `visualization`, `results_summary`, and `tests`. Source modules remain together under `src` where needed to preserve imports. Folder README files point to their actual implementations; scripts are not duplicated merely to fit categories. Large EXP3 checkpoint/evaluation ledgers and detailed raw EXP4 ledgers (~38.7 GB within its results tree) and raw AIS/environmental datasets are not included. Compact original numerical results are included. `ORIGINAL_FILE_MAPPING.csv` lists every inclusion and exclusion within the selected source trees.

All original files remain untouched. Existing source algorithms, seeds, budgets and numerical parameters are preserved. Portability edits and new infrastructure are documented in `CODE_MODIFICATIONS.md`. Modified source/configuration identities intentionally differ from historical identities; do not use the copies to resume old runs.

## Release conditions

Reconcile manuscript counts and map every table/figure to its script; obtain author approval for licensing and citation metadata; confirm data permissions and exact input availability; resolve the documented runtime limitation; and independently verify full reproduction before making that claim. Nothing has been published automatically.
