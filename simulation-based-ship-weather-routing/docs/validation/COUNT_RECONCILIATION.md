# Optimization counts and accounting boundary

The supplied manuscript totals were checked against original saved evidence on 2026-12-11, without executing an optimizer or simulator.

| Experiment | Runs | Optimization evaluations | Original evidence |
|---|---:|---:|---|
| EXP1 | 90 | 216,000 | `pelny_20261116_210153_264873/results.csv`, sum of `evaluations` |
| EXP2 | 600 | 360,000 | `runs/full_20261117T142539658150Z/runs.csv`, sum of `simulator_calls` |
| EXP3 | 900 | 7,372,800 | Read-only `runs/full/checkpoints.sqlite`, optimization task count and sum of `calls` |
| EXP4 | 32,460 | 389,520,000 | Original supplementary stage `run_metadata.csv` tables, sum of `evaluations` |
| **Total** | **34,050** | **397,468,800** | Sum of all four experiments |

[COUNT_EVIDENCE.json](COUNT_EVIDENCE.json) records the calculation, source-table hashes and EXP4 stage breakdown. `python tools/verify_counts.py` independently checks the packaged tables and EXP3 phase records.

## Discrepancies explicitly recorded

The earlier preparation draft contained a 33,990-run claim, which is 60 below the evidence. It also retained a stale row calling the 397,468,800 total unverified after final EXP3 was added. Those documentation inconsistencies are corrected here; the original versions remain in the external audit backup. No source result, seed, budget or configuration was adjusted. All totals supplied in the current request agree with the evidence. Actual wording in manuscript version 29 cannot yet be checked because that PDF was not located.

## Calls outside the optimization total

EXP1 separately replays 60 final-population members for each run at 30 s, and its 15 s reevaluation table contains 5,400 records. EXP2 reports 361,680 main-study simulator calls including diagnostics, distinct from 360,000 optimizer calls, plus a separate scaling benchmark. EXP3 records 698,320 actual Monte Carlo calls and 32,480 diagnostic calls, giving 8,103,600 simulator calls across its phases. Its 698,621 Monte Carlo tasks are not identical to actual calls: 301 tasks had no nominal solution. Thus 397,468,800 must be labelled optimization-stage evaluations, not all trajectory simulations.

EXP4 stages are main 4,320, scaling 27,000, ablation 240, and five sensitivity groups of 180. Main D=80 and scaling D=80 share seeds; executed-task counts do not imply independent statistical replication.
