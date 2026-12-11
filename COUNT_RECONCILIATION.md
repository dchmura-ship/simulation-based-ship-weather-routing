# Reconciliation of reported counts

| Claim | Current independent check | Interpretation |
|---|---|---|
| EXP1: 90 optimization runs | 90 rows, 216,000 summed optimization evaluations; all 7 recorded input/source hashes match | Confirmed |
| EXP1: 5,400 trajectory reevaluations | 5,400 rows in `verification_15s.csv`; zero changed feasibility classifications | Confirmed for the 15 s table |
| EXP2: 600 optimization runs | 600 rows, sum of `simulator_calls` = 360,000; all 16 source hashes match | Confirmed |
| EXP4: 32,460 optimization runs | 32,460 saved gzip files and 32,460 derived run-metadata records | Confirmed at file/derived-record level |
| EXP4: 389,520,000 evaluations | Sum of recorded run-metadata evaluations; agrees with saved plan and audit | Confirmed without rerunning simulations |
| EXP4: 4,881,000 checkpoints | Independently streamed/count-checked all original supplementary convergence CSV rows | Confirmed |
| EXP3: final v3 | 900 database optimization tasks; 7,372,800 calls | Confirmed |
| All experiments: 33,990 runs | Actual total = 34,050 | Preliminary claim is 60 too low |
| All experiments: 397,468,800 trajectory evaluations | Located optimization count = 390,096,000; residual 7,372,800 = 900 Ă— 8,192 | Not verified; appears to count optimization only |

The final v3 database now confirms 30 cases × 10 restarts × 3 methods = 900 runs at 8,192 evaluations each. The combined total is **34,050 runs** and **397,468,800 optimization evaluations**. EXP3 additionally records 698,320 Monte Carlo simulator calls and 32,480 diagnostic calls, totaling 8,103,600 calls for EXP3. No count or configuration was adjusted.

EXP1's runner separately reevaluates all 60 final-population members at 30 s for every run (90 Ă— 60 = 5,400 additional calls) before its 15 s front/representative checks. Thus 5,400 describes the saved 15 s reevaluation table, not every post-optimization simulator call. EXP2 records 361,680 main-study simulator calls including diagnostics, versus 360,000 optimizer calls, and has a separately reported scaling benchmark. EXP3's plan also includes Monte Carlo and validation calls. A manuscript phrase such as â€śtotal trajectory evaluationsâ€ť needs a precise inclusion rule; the preliminary total cannot be presented as all simulator invocations on current evidence.

EXP4 stages independently counted: {"ablation": 240, "main": 4320, "scaling": 27000, "sensitivity_budget": 180, "sensitivity_elites": 180, "sensitivity_nomoto_K_per_s": 180, "sensitivity_nomoto_T_s": 180, "sensitivity_population": 180}. Main D=80 and scaling D=80 share seeds and are not independent replications; both were scheduled and are counted as executed tasks.
