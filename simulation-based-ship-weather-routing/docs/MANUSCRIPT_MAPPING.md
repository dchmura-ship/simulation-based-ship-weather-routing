# Manuscript figures and tables: correspondence status

The requested `Simulation_Based_Multiobjective_Optimization_for_Ship_Weather_Routing-29.pdf` was not present in the accessible supplied locations or the inspected repository tree. Consequently, no figure/table number, caption, panel composition, rounded value or manuscript disclosure has been certified. This is a material outstanding review item, not an assertion that the figures are absent from the manuscript.

[RESULT_ARTIFACT_INDEX.csv](RESULT_ARTIFACT_INDEX.csv) enumerates every packaged result CSV/JSON/PNG/PDF with a hash and candidate source references. Literal filename matches identify candidates, not proven production provenance. Entries without a source match remain explicit. The following associations were checked against the code and saved-result entry points:

| Experiment and output family | Script or implementation | Saved evidence | Available reproduction |
|---|---|---|---|
| EXP1 scenario results and statistical tables | `EXP1/src/run_full.py`, `EXP1/analysis/reproduce_statistics.py` | `results.json`, `summary.csv`, `friedman.csv`, `wilcoxon_holm.csv` | Both inferential tables checked from original JSON |
| EXP1 numerical verification | `EXP1/src/run_full.py` | `verification_15s.csv`, `fronts/*/front_15s_replayed.csv` | Inspect saved results; reevaluation requires simulator |
| EXP1 route comparison | `EXP1/src/plot_results.py` | Saved fronts/representatives; omitted cases/forcing | Requires original case, AIS and environmental data |
| EXP2 graph comparisons and initialization effects | `EXP2/src/exp2/report.py` | `graphs.csv`, graph paired differences, runs, paired effects, `statistics.json` | Primary inference checked; maps/fronts need complete per-case results and forcing |
| EXP2 convergence, resource and secondary analyses | Original EXP2 report and secondary-analysis modules; exact producer requires artifact-level review | Convergence/resource/scaling/secondary result tables | Saved tables included; full numbered correspondence pending |
| EXP3 nominal tradeoffs and optimization convergence | `EXP3/src/reporting.py` | `figures/nominal_tradeoffs.png`, `figures/optimization_convergence.png` | Figures included; regeneration needs omitted nominal-front/convergence ledgers |
| EXP3 robustness and paired inference | `EXP3/src/reporting.py`, `EXP3/src/analysis_stats.py`, saved-statistics wrapper | `figures/robustness.png`, restart summaries, paired effects and `statistics_balanced.json` | One arrival comparison plus 36 Holm corrections checked; full report needs raw trial/checkpoint data |
| EXP3 numerical/model/control sensitivity | `EXP3/src/reporting.py` | Numerical convergence, model sensitivity, control-grid sensitivity and ETA tables | Saved evidence available; diagnostics not rerun |
| EXP4 descriptive comparison, scaling, ablation and sensitivity | `EXP4/visualization/rebuild_saved_report.py` | `EXP4/src/audit_full/runs_checked.csv`, `results_summary/rebuilt_report/` | 13 PNG/PDF figures and summary statistics rebuilt from all saved run records |
| EXP4 supplementary indicators, convergence, fuel and covariance analyses | `EXP4/analysis/exp4_supplementary.py` | Stage-specific `results_summary/supplementary/` tables | Compact outputs included; full reconstruction requires original ledgers/shards |
| EXP4 trajectories and original full export suite | `EXP4/src/reporting.py` | Complete trajectories/environment omitted | Requires original inputs and full saved state |

All result paths in the table are relative to the named experiment unless fully qualified. Manuscript-specific figure/table numbering is intentionally absent. To complete this review, supply the version 29 PDF, enumerate every numbered figure/table and supplement, match captions and values to exact artifacts, record transformations and rounding, and identify any unmatched items. A visually similar plot is insufficient evidence of provenance.
