# Reproduction levels and execution policy

## 1. Full computational reproduction — not verified

Requires exact licensed inputs, frozen cases, matching software versions, original scientific protocol and substantial computation. External inputs are deliberately absent. Full execution commands are documented per experiment for later use, not run during this task. No result or readiness gate was bypassed. Do not report this repository as a fully verified reproduction.

Use a separate virtual environment per experiment. For example, from repository root on Windows:

```powershell
py -3.12 -m venv .venv-exp1
.\.venv-exp1\Scripts\Activate.ps1
python -m pip install -r EXP1/requirements.txt
```

EXP1's recorded Python is 3.12.14. EXP2 records Python 3.12.14 and package constraints, not a complete historical lock. EXP4's historical run used Python 3.14.7 and the included complete `requirements-lock.txt`. EXP3's original v3 locks and historical runtime evidence are included. Package availability on an external index was not tested. No dependency was downloaded during preparation. Recorded exact versions are evidence, not a guarantee of future package availability.

The audit host's available Python 3.14.7 environment loaded NumPy, SciPy and Matplotlib, but importing netCDF4 failed under Windows application-control policy. This is a material runtime blocker for simulation/data preparation. It was not bypassed. Successful statistics-only checks do not prove simulator imports work.

Run commands from the documented working directory; relative external-data paths resolve there. Never edit seeds, precision, algorithms or stopping criteria to satisfy a reported total. Restored source, data and library identities must be checked before interpreting reruns. New portable paths and byte-level edits create new run identities. Historical checkpoints must not be resumed using a different identity.

## 2. Lightweight functional verification — performed in part

`python tools/validate_repository.py` checks syntax using AST parsing without execution, parses JSON/CSV, checks the required layout, and verifies payload hashes after the manifest exists. It does not establish physical validity or scientific equivalence.

Statistics/indicator checks use the original function definitions without importing optimizer/simulator entry points. They reproduced EXP1's two statistical tables and EXP2's primary tests to 1e-12 tolerance. The original EXP4 150-comparison HV/IGD+ unit check passed. These small numerical tests use synthetic unit-test inputs only; no artificial experimental results are created.

Original test modules remain in `src`; some include simulator evaluations or external-input requirements. They are not automatically run by the packaging validator.

## 3. Tables and figures from saved results — verified subset

EXP1: `python EXP1/analysis/reproduce_statistics.py`. Uses original JSON precision and the original `statistics` function; writes separate recomputed tables and checks the originals. Reading rounded/parsed CSV instead changes one near-tie-sensitive Wilcoxon result; no source value was changed to conceal that discrepancy.

EXP2: `python EXP2/analysis/reproduce_statistics.py`. Uses original paired-inference/Holm functions with saved case effects and variability strata. Reproduces primary inference; original map generators still require environmental and AIS inputs.

EXP4: `python EXP4/visualization/rebuild_saved_report.py`. Uses the original report implementation with a separate saved-audit adapter, content-hash checks and a fixed historical result ID. Rebuilds the 32,460-record summary, bootstrap intervals, paired HV tests, and 13 figures. `python EXP4/tests/check_indicators.py` verifies original HV/IGD+ routines. Full supplementary regeneration needs omitted large ledgers and postprocessing state; do not interpret this subset as all manuscript figure reproduction.

EXP3: `python EXP3/analysis/check_saved_statistics.py` reproduces one saved arrival-success comparison and verifies all 36 Holm corrections. Full regeneration requires the deliberately omitted large result ledgers and external inputs. The final manuscript was unavailable, so no numbered manuscript table/figure mapping is certified.
