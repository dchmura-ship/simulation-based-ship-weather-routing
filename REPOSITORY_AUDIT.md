# Repository audit

Audit date: 2026-12-10. Outcome: transparent, traceable **review draft** with all four final source versions identified; publication approvals, external inputs and independent full reproduction remain outstanding.

## Search and version selection

The starting workspace contained only empty `work` and `outputs` directories. Relevant neighboring Codex workspaces were discovered by filenames, then inspected recursively. Source-referenced publication/data directories were inspected read-only. Source versions were selected by completed-run provenance and matching hashes, not modification time. Some unrelated historical test directories denied access; this is a search limitation. The final manuscript was not found.

- EXP1: `experiment1_full/pelny_20261116_210153_264873` has `COMPLETE.json`, 90 saved run records and all seven recorded source/input hashes matching current originals. Earlier v2–v7 and GECCO-style EXP1 packages were not selected as the final experiment. The historical v6 time-step study is included separately, with its own model, rather than silently mixed into full_1.
- EXP2: `exp2_baltic_v2/runs/full_20261117T142539658150Z` records a complete 30-case series, 600 optimization runs and 16 matching source hashes. The earlier graph revisions, v1, and unrelated GECCO EXP2 packages do not establish this final protocol.
- EXP3: author-supplied `exp3_controlspace_v3` replaces the earlier historical alternatives. All 57 checked provenance files match. The full database contains 900 optimization runs, 7,372,800 optimizer calls and 8,103,600 total simulator calls. All 701,843 payload hashes and all 900 evaluation-journal row counts/boundaries were verified read-only. Source, configuration and compact summaries are included; large ledgers remain external. Detailed audit: EXP3/REPOSITORY_AUDIT.md.
- EXP4: saved run `2d0b83f090a81614ed21577b50d6533007bdb1aa957fd0056f5307397c7fbde4` has 32,460 gzip results. Nine saved source/configuration/data/environment hashes match originals. The plan, compact audit and supplementary run metadata agree on 389,520,000 evaluations. All 4,881,000 supplementary checkpoint rows were counted without reevaluation. A stale delivery status says the full benchmark was not run; later completed-run files and full supplementary audit establish that it was completed. This demonstrates why a single status file or timestamp is insufficient.

## Inclusions, exclusions and modifications

`ORIGINAL_FILE_MAPPING.csv` is the row-level inventory for selected source trees, including excluded files and reasons. Source-root aliases are defined in `SOURCE_ROOTS.md`. Included copies have original and destination SHA-256 values; very large excluded payloads were inventoried by name/size without hashing all bytes. `REPOSITORY_MANIFEST.csv` hashes deliverable payloads. Its self-hash and recursive checksum files are excluded by explicit rule.

Included: original algorithms, simulator code, graph initialization, original statistical/visualization functions, experiment parameters and seeds, EXP1 scalar results/fronts and reevaluation table, EXP2 scalar results/statistics, EXP4 compact derived supplementary outputs and full run-level audit. Raw AIS tracks and environmental cubes are excluded pending rights review. Caches, locks, temporary files, unrelated rendered packages and historical pilots are excluded. Large ledger omission is explicit; the complete ZIP is the complete *prepared draft*, not all original raw experimental output.

Path edits apply only to copies. Flat/package source layouts remain intact. New thin launchers and saved-result wrappers do not implement replacement algorithms. `CODE_MODIFICATIONS.md` records changes; original readiness and historical resume checks remain intact. Every copied original is rehashed before packaging. No source was edited, moved, deleted, or overwritten.

## Independent checks versus inherited evidence

Independently checked: relevant source hashes, EXP1/EXP2 row counts and evaluation sums, EXP4 file count, run-metadata count/evaluation sum, every supplementary convergence row count, Python syntax, JSON/CSV structure, packaged file presence and checksums, EXP1/EXP2 statistical reproduction, EXP4 small HV/IGD+ checks and saved-report rebuilding.

Inherited, not repeated: original full raw EXP4 feasibility/Pareto audit and its 223 trajectory replay checks, historical model tests, full simulation outputs, scientific calibration, and historical runtime hardware claims. The 38 GB result ledger was not fully decompressed or revalidated in this task. Exact simulator import and NetCDF reopening failed because of host application-control policy. No optimization or trajectory reevaluation was launched.

## Scientific discrepancies and limitations

The completed EXP3 v3 evidence confirms that the preliminary run total is 60 too low; see `COUNT_RECONCILIATION.md`. Evaluation scope must distinguish optimizer calls, graph diagnostics, final-population replay, time-step verification, scaling, and Monte Carlo sensitivity.

EXP1's saved statistics reproduce from original JSON precision. A default pandas CSV round trip changed the `final_distance_m`, full-versus-waves Wilcoxon raw p-value from 0.0145380161702632 to 0.015655734686798 in the audit environment. The original source tables and values remain unchanged; the adapter follows the original JSON aggregation path. This is relevant to reproducibility of tied/near-tied values, not a reason to round or silently change the test.

EXP3 v3's 2,320 saved convergence checks report passing; they were not re-simulated during packaging. EXP4 uses a SciPy private interpolation API (`_find_indices`), strengthening the need for the recorded version. EXP4 main and scaling at D=80 share seeds; count them as scheduled tasks, not independent replications. Fuel/CO2 proxies and reference-vessel assumptions are not validated operational fuel savings. Missing land/bathymetry data and historical environmental selection limit navigation/safety claims.

All four final experiment configurations have now been located. Full reproduction and a manuscript-by-manuscript table/figure match remain unverified. The licensing file and citation authors are deliberately pending author approval. No GitHub publication occurred.
