# EXP3 v3 audit

The author supplied the missing final `exp3_controlspace_v3` directory. Its complete checkpoint database, frozen nominal outcomes, saved configuration and provenance identify the final study. The root and completed-run configurations agree. Historical v1/v2 alternatives are not included.

Read-only checks confirmed all 57 relocated non-vendor provenance hashes, all 701,843 canonical checkpoint payload hashes, 900 nominal optimization tasks, and 7,372,800 optimizer evaluations. Phase sums confirm 8,103,600 total simulator calls. All 900 original evaluation journals were scanned and counted: 7,372,800 lines, with first/last evaluation indices 1 and 8,192 in each journal. These large files were inspected but are excluded from this compact package.

The original 2,320 numerical-convergence rows all report passing. No trajectory was reevaluated. Original statistics reproduced for one saved arrival-success comparison and all 36 Holm adjustments; other complete analysis/figure regeneration was not performed. Scientific functions were not rewritten.

This package matches the earlier compact experiment-source archives: code, configuration, analysis/visualization scripts, compact final summaries, selected overview figures, input restoration inventory and audit. Full checkpoint/evaluation ledgers, large tables, individual trajectories and thousands of plots are omitted deliberately, along with raw AIS/environment arrays, vendor binaries, caches and pilot runs. `ORIGINAL_FILE_MAPPING.csv` lists per-file inclusions/exclusions. Original files were never modified.

The prior missing-EXP3 limitation is now resolved for source/version identification. The global count discrepancy is confirmed: 90 + 600 + 900 + 32,460 = **34,050 optimization runs**, not 33,990. Optimization evaluations total **397,468,800**. That is not the count of every simulator invocation, since it excludes Monte Carlo and diagnostics. No configurations or data were changed to force agreement.

Final manuscript mapping, independently repeated full computation, external-data permissions, citation authors and software license remain unverified/pending. Historical absolute paths in metadata were sanitized, while scientific values and recorded original fingerprints are preserved as evidence.
