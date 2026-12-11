# Reproducibility

## Scope and evidence

This repository supports inspection of the experimental implementations, verification of recorded counts, and selected analyses of saved numerical results. These activities are distinct from independent end-to-end computational reproduction, which has not been demonstrated. No optimization, trajectory simulation, pilot or numerical replay was run during this preparation.

The original source algorithms, execution configurations, seeds and numerical results are preserved. Earlier portability changes are documented in [source modifications](docs/provenance/CODE_MODIFICATIONS.md). Recorded historical hashes describe the originals; current payload hashes describe the distributed files. Never bypass run-identity or readiness checks to reuse historical checkpoints.

## Environment and installation

Install each experiment in its own virtual environment using its requirements file, as described in [README](README.md). Historical dependency records are retained with each experiment. EXP1/EXP2 record Python 3.12.14; EXP4 records Python 3.14.7. EXP3 records its original compiled-engine environment. EXP2 lacks a complete historical lock, and some EXP1 plotting pins reflect the preparation environment rather than the historical run. Version constraints alone do not prove numerical identity or artifact availability.

The historical workflows include Windows-specific locking and process assumptions. EXP4 also uses a private SciPy interpolation method, making its historical SciPy pin material. A previous host application-control policy blocked netCDF4 DLL loading; no bypass was attempted. Statistical checks do not establish simulator importability. Clean installation on a second machine and full runtime validation remain outstanding.

## Lightweight checks

From the repository root:

```powershell
python tools/validate_repository.py
python tools/verify_counts.py
```

The static validator parses Python without importing experimental modules, checks JSON/CSV structure and validates manifest hashes. The count utility reads only packaged saved records. Neither establishes model accuracy or physical validity. Historical simulation-based tests remain available, but are not automatically invoked.

## Saved-result analyses

| Command from repository root | Inputs and verified scope | Generated output |
|---|---|---|
| `python EXP1/analysis/reproduce_statistics.py` | Original unrounded `results.json`; original Friedman and Wilcoxon/Holm implementation, tolerance 1e-12 | `EXP1/results_summary/recomputed_statistics/` |
| `python EXP2/analysis/reproduce_statistics.py` | Saved case effects, strata and original paired-inference/Holm functions; primary tests, tolerance 1e-12 | `EXP2/results_summary/recomputed_statistics/primary.json` |
| `python EXP3/analysis/check_saved_statistics.py` | One arrival-success comparison, tolerance 1e-10; all 36 Holm adjustments, tolerance 1e-12 | Console check only |
| `python EXP4/tests/check_indicators.py` | Original HV/IGD+ functions on synthetic unit-test inputs; no synthetic experimental evidence | Indicator validation artifacts |
| `python EXP4/visualization/rebuild_saved_report.py` | 32,460 audited records; descriptive summaries, vessel bootstrap, paired HV tests and 13 figures | `EXP4/results_summary/rebuilt_report/` |

Run checks in a disposable copy if preserving the supplied derived outputs for comparison. EXP4 report regeneration overwrites its derived report and creates a report ZIP. The stored source run table remains in `EXP4/src/audit_full/runs_checked.csv`; the duplicate table in the distributed report was removed, and is recreated by the command. Do not overwrite original raw research directories.

EXP1's unrounded JSON is essential: a CSV round trip alters a near-tie-sensitive Wilcoxon result. This discrepancy is retained in the provenance documentation. EXP2 maps/fronts need complete per-case results and forcing. EXP3's `main.py report` intentionally rejects standalone reporting; do not start full/resume merely to regenerate figures. EXP4's saved report does not reconstruct all checkpoint indicators, IGD+ histories, covariance analyses or trajectory maps. Reproduced subsets must not be described as every manuscript table and figure.

## Full computation and external inputs

Restore the exact licensed AIS and environmental files and frozen cases using [DATA_AVAILABILITY](DATA_AVAILABILITY.md) and the input inventories. Confirm content hashes before execution. New downloads of analysis/forecast products may differ from historical revisions. Do not change case selection, seeds, numerical tolerances, solver, population, evaluation budget or stopping criteria to obtain a preferred outcome.

Full commands and working directories are documented in each experiment's README. EXP3 requires its original audit/test/design/pilot/readiness workflow before full execution. Full EXP4 preparation scans approximately 108 million AIS rows; its historical six-worker execute interval was about 79.6 hours, excluding other stages. EXP3's saved active wall time was about 21.65 hours with four compiled-engine workers. These are historical observations, not execution-time guarantees.

## Statistical and scientific limits

Runs are not universally independent units. EXP2 inference aggregates restarts within cases, EXP3 uses paired scenario/restart/case aggregation, and EXP4 aggregates cases within seven vessels. EXP4 main D=80 and scaling D=80 share seeds and must not be treated as independent replication. Conditional-common-feasibility analyses retain their sample restrictions. Empty fronts, failed cases and non-significant comparisons remain in the evidence.

Reference-vessel fuel and emissions are uncalibrated proxies; the environmental mask is not a navigational chart. Numerical convergence does not establish real-vessel calibration, forecast-error realism, navigation safety or general superiority of an optimizer. The manuscript PDF and complete numbered correspondence are still needed; see [mapping status](docs/MANUSCRIPT_MAPPING.md).

## Integrity and updates

`REPOSITORY_MANIFEST.csv` lists payload paths, sizes and SHA-256 hashes, excluding itself and `SHA256SUMS.txt`. `SHA256SUMS.txt` additionally covers the manifest and excludes itself. `.gitattributes` disables automatic line-ending conversion: the initial Git import normalized 495 files and invalidated byte-level checks even though textual content was unchanged. This review copy restores the original packaged bytes for scientific files. Do not regenerate checksums to conceal an unexplained scientific change.
