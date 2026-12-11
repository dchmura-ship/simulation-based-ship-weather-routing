# Simulation-Based Multiobjective Optimization for Ship Weather Routing

**Dominik Chmura and Rafał Dreżewski**  
AGH University of Krakow

Scientific software and selected numerical evidence supporting the manuscript *Simulation-Based Multiobjective Optimization for Ship Weather Routing*, prepared for submission to *Simulation Modelling Practice and Theory* (Elsevier). No acceptance or publication status is asserted.

## Scientific objectives

The experiments investigate simulation-based multiobjective ship weather routing under a common reference-vessel modelling framework. They examine environmental forcing, graph-based initialization, control-space optimization, robustness to synthetic environmental perturbations, and probabilistic versus evolutionary search. Fuel, travel time and exposure are model-dependent objectives or proxies; the study does not establish operational fuel savings or navigational safety.

## Experiments

| Experiment | Scientific scope | Optimization runs | Optimization-stage evaluations |
|---|---|---:|---:|
| [EXP1](EXP1/README.md) | NSGA-II under full, wave-only and current-only forcing; numerical reevaluation of saved solutions | 90 | 216,000 |
| [EXP2](EXP2/README.md) | Static/dynamic graph paths and graph-seeded versus random-initialized NSGA-II across 30 AIS-derived cases | 600 | 360,000 |
| [EXP3](EXP3/README.md) | Final controlspace v3: random NSGA-II, scalar ACO and ACO-seeded NSGA-II; held-out perturbation analysis | 900 | 7,372,800 |
| [EXP4](EXP4/README.md) | MOEDA, NSGA-II, random search and A*-seeded NSGA-II; scaling, ablation and sensitivity studies | 32,460 | 389,520,000 |
| **Total** | | **34,050** | **397,468,800** |

These are executed optimization-task counts, not counts of independent statistical units. Monte Carlo, numerical diagnostics and post-optimization reevaluations are excluded from the evaluation column. [Count reconciliation](docs/validation/COUNT_RECONCILIATION.md) records the evidence and the earlier 33,990-run discrepancy.

## Repository structure

```text
EXP1/ ... EXP4/
  src/               original experimental implementations and execution configurations
  configs/           configuration locations and design notes
  cases/             external-input requirements and case restoration guidance
  analysis/          saved-result checks and original analysis implementations
  visualization/     figure/report entry points
  results_summary/   selected saved numerical results and figures
  tests/             lightweight checks or pointers to historical tests
docs/
  data/              input hashes, environmental metadata and restoration inventory
  provenance/        source identities and documented portability changes
  validation/        count evidence and validation scope
  licensing/         proposed license and dependency review
tools/               integrity and static-validation utilities
```

Internal preparation inventories are retained separately in the author's review backup. Scientifically relevant provenance remains in this repository. Large raw result ledgers, AIS archives and environmental arrays are deliberately excluded.

## Installation

Use a separate environment for each experiment. Historical Python versions are 3.12.14 for EXP1/EXP2 and 3.14.7 for EXP4; EXP3's recorded environment is in `EXP3/results_summary/provenance.json` and `EXP3/requirements-lock.txt`. These records are historical evidence, not a guarantee of current package availability.

Example for EXP1 on Windows, from the repository root:

```powershell
py -3.12 -m venv .venv-exp1
.\.venv-exp1\Scripts\Activate.ps1
python -m pip install -r EXP1/requirements.txt
```

For EXP2 or EXP3, substitute its requirements file in a compatible dedicated environment. EXP4 uses `python -m pip install -r EXP4/requirements-lock.txt`. The root `requirements.txt` is an index, not a combined environment. EXP2 has broad constraints rather than a complete historical lock. See [dependency review](docs/licensing/DEPENDENCIES.md) before redistributing environments or binaries.

## Reproduce selected analyses from saved results

The static integrity check requires only Python's standard library. The analysis commands require NumPy, pandas, SciPy and/or Matplotlib in a compatible environment. Run from the repository root:

```powershell
python tools/validate_repository.py
python EXP1/analysis/reproduce_statistics.py
python EXP2/analysis/reproduce_statistics.py
python EXP3/analysis/check_saved_statistics.py
python EXP4/tests/check_indicators.py
python EXP4/visualization/rebuild_saved_report.py
```

These entry points do not execute optimizers or trajectory simulations. EXP1 and EXP2 write separate recomputed statistics. EXP3 checks one saved arrival-success comparison and all 36 Holm adjustments. EXP4 rebuilds a report with 13 figures from 32,460 saved run records; its report command overwrites only the derived `EXP4/results_summary/rebuilt_report/` output, so use a separate working copy when comparing the distributed report. It does not regenerate every supplementary analysis. [Reproducibility](REPRODUCIBILITY.md) explains the verified scope and output paths.

## Execute the experiments

Full execution requires restoration of the original external inputs and compatible environments. The following commands are computationally expensive and were not executed during repository preparation:

| Experiment | Working directory | Full-study entry point |
|---|---|---|
| EXP1 | `EXP1/src` | `python run_full.py` |
| EXP2 | `EXP2/src` | `python main.py prepare`, then `python main.py full` |
| EXP3 | `EXP3/src` | Original audit/test/design/pilot and readiness workflow, then `python main.py full`; see EXP3 README |
| EXP4 | `EXP4/src` | `python experiment.py prepare`, `python experiment.py plan`, then `python experiment.py full --workers 1` |

Preserve all original seeds, budgets, numerical tolerances and readiness checks. Historical checkpoints must not be resumed under modified source, input or configuration identities. Several original workflows assume Windows. Do not treat smoke, pilot, scaling or trajectory-replay commands as lightweight tests.

## External data and limitations

[Data availability](DATA_AVAILABILITY.md) identifies Danish AIS, Copernicus Marine currents/waves and ERA5 inputs, their required placement and recorded hashes. Exact historical extracts and frozen case files are needed; a new download or regenerated cohort is not automatically equivalent. Redistribution rights for the particular input extracts and derived identifiers require author review.

Full computational reproduction has not been independently demonstrated. The available validation covers static checks, original recorded evidence and selected saved-result analyses. Complete EXP3 and EXP4 reanalysis requires omitted raw ledgers; route maps require external forcing and cases. A Windows application-control restriction prevented netCDF4 imports on the earlier audit host. The manuscript version 29 PDF has not yet been supplied to this review, so numbered figure/table correspondence remains unverified. See [output correspondence](docs/MANUSCRIPT_MAPPING.md) and [remaining limitations](docs/validation/MISSING_FILES.md).

## Citation, authorship and licensing

For the scientific work, cite Dominik Chmura and Rafał Dreżewski, *Simulation-Based Multiobjective Optimization for Ship Weather Routing*, using the final bibliographic details when available. For software, record the repository URL and exact reviewed commit or archive checksum. [CITATION.cff](CITATION.cff) contains the supplied author names; software authorship still requires confirmation. No ORCID, DOI, release date or acceptance information has been inferred.

The existing [LICENSE](LICENSE) remains unchanged and grants no open-source license. [BSD-3-Clause](docs/licensing/BSD-3-Clause.PROPOSED.txt) is a proposal only, subject to ownership verification and explicit author approval. It does not license external data or third-party dependencies. [Attribution and preparation disclosure](docs/ATTRIBUTION_AND_AI_USE.md) records the scope of AI-assisted repository preparation.
