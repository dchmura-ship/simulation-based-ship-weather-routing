EXP4 — ENGLISH REPORT

Open report.html in a web browser. Keep all files in this folder together.
Includes 13 figures, each exported as PNG and PDF, and four local CSV data tables plus the linked original run table.

From repository root, run: python EXP4/visualization/rebuild_saved_report.py.
This separate adapter validates packaged saved-result hashes.
Generation reads all 32,460 audited run-level records, recalculates descriptive
statistics, vessel-level bootstrap intervals and paired HV tests, and rebuilds
all figures. Final HV values come from the validated raw-result audit.
No optimizer or trajectory simulation is rerun. Outputs use the documented repository directory.

DATA DICTIONARY
success / success_rate: at least one feasible route in a run / fraction of successful runs.
candidate_feasibility: fraction of evaluated candidates satisfying constraints.
hypervolume / mean_hv: normalized final HV / arithmetic mean across runs; larger is better.
seconds / mean_seconds: worker wall time per run / mean worker wall time in seconds.
front_size: number of points on the saved feasible Pareto front.
D: number of control variables. budget: number of optimizer evaluations.
population: population size. extra: additional parameter settings as JSON.
restart: restart index. mmsi: vessel identifier. case_id: frozen AIS case identifier.
ci95_low / ci95_high: percentile bootstrap confidence limits, resampling vessels.
ship_weighted_mean: mean after averaging restarts within cases and cases within vessels.
a / b: compared methods. mean_hv_difference: vessel-level mean HV(a) minus HV(b).
p: paired Wilcoxon p-value. p_holm: Holm-adjusted p-value for all method pairs
within the same stage, scenario, and dimension. n_ships: number of paired vessels.

SCOPE
This package covers the full dataset, but is not the original complete export suite.
IGD+, checkpoint convergence, trajectory maps, and detailed fuel/covariance analyses
are not included. See report.html for scientific interpretation and limitations.
The ZIP is a shareable report bundle, not a standalone experiment installation.

The run table is retained at ../../src/audit_full/runs_checked.csv; the report links there. Regeneration recreates the duplicate runs.csv in this folder.
