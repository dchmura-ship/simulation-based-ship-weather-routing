# Historical portability modifications

This document records changes made before the present publication cleanup. It is retained for scientific provenance; the current cleanup does not change experimental Python modules or execution configurations. Current publication-file identities are recorded in the source mapping and root manifest.


No optimization or simulation algorithm has been replaced. Numerical settings and stopping criteria are retained. The CSV mapping gives original and copied SHA-256 values. Original files were opened read-only. Byte-level changes (including newline normalization) are listed below. Historical result hashes refer to originals, not modified copies. Never bypass source-identity or readiness gates to resume old runs.

- `EXP1/src/audit.py`: Path portability only where applicable; original source layout retained
- `EXP1/src/bootstrap.py`: Path portability only where applicable; original source layout retained
- `EXP1/src/run.ps1`: New thin PowerShell launcher; uses the activated Python environment and forwards arguments. No scientific implementation added.
- `EXP2/src/bootstrap_local.py`: Path portability only where applicable; original source layout retained
- `EXP2/src/config.json`: External input paths made relative; all numerical configuration values retained
- `EXP2/src/run.ps1`: New thin PowerShell launcher; uses the activated Python environment and forwards arguments. No scientific implementation added.
- `EXP4/src/inspect_inputs.py`: Path portability only where applicable; original source layout retained
- `EXP4/src/config.json`: External input paths made relative; all numerical configuration values retained
- `EXP4/src/run.ps1`: New thin PowerShell launcher; uses the activated Python environment and forwards arguments. No scientific implementation added.
- `EXP1/analysis/historical_stability_v6/audit.py`: Historical time-step study, separate model version; only dependency/data paths changed where present
- `EXP1/analysis/historical_stability_v6/bootstrap.py`: Historical time-step study, separate model version; only dependency/data paths changed where present
- `EXP2/results_summary/departure_day_cluster_sensitivity.json`: Remove local executable/path metadata only; statistical values unchanged
- `EXP2/results_summary/progress.json`: Remove local executable/path metadata only; statistical values unchanged
- `EXP2/results_summary/provenance.json`: Remove local executable/path metadata only; statistical values unchanged
- `EXP2/results_summary/scaling_summary.json`: Remove local executable/path metadata only; statistical values unchanged
- `EXP2/results_summary/secondary_statistics.json`: Remove local executable/path metadata only; statistical values unchanged
- `EXP2/results_summary/statistics.json`: Remove local executable/path metadata only; statistical values unchanged
- `EXP4/results_summary/supplementary/validation.json`: Sanitize local-path metadata if present; preserve numerical outputs
- `EXP4/results_summary/supplementary/campaign_cost.json`: Sanitize local-path metadata if present; preserve numerical outputs
- `EXP4/results_summary/supplementary/configurations.json`: Sanitize local-path metadata if present; preserve numerical outputs
- `EXP4/results_summary/supplementary/physical_models.json`: Sanitize local-path metadata if present; preserve numerical outputs
- `EXP4/results_summary/supplementary/statistical_protocol.json`: Sanitize local-path metadata if present; preserve numerical outputs
- `EXP4/results_summary/supplementary/saved_indicator_spot_checks.json`: Sanitize local-path metadata if present; preserve numerical outputs
- `EXP4/results_summary/supplementary/availability_by_configuration.json`: Sanitize local-path metadata if present; preserve numerical outputs
- `EXP4/results_summary/supplementary/normalization_and_references.json`: Sanitize local-path metadata if present; preserve numerical outputs
- `EXP4/results_summary/provenance/source_code_and_metadata_hashes.json`: Remove local interpreter paths only
- `EXP4/results_summary/provenance/library_versions.json`: Remove local interpreter paths only
- `EXP4/src/audit_full/audit_results.json`: Saved full-run audit; local-path metadata sanitized if present
- `EXP4/results_summary/full_plan.json`: Historical plan; machine-specific source root redacted
- `EXP4/analysis/exp4_supplementary.py`: Relocate original supplementary postprocessor to repository paths; algorithms unchanged; historical identity gate remains enforced

Generated documentation, verification tools and thin launchers are new repository infrastructure, not experimental implementations.

- `EXP4/visualization/rebuild_saved_report.py`: Separate copy of original report generator: source root and output directory relocated; historical saved-audit SHA-256 checks replace recomputed live-experiment identity ONLY in this analysis adapter; original optimizer/resume gates unchanged. Historical validation labeled explicitly; ZIP avoids self-inclusion. Scientific statistics and figures unchanged.

Additional generated infrastructure: EXP1/EXP2 saved-statistics wrappers extract original function definitions without importing simulation entry points; the EXP4 unit-test wrapper invokes original indicator checks; the root validator uses only standard-library parsing/checksums. Report-adapter README commands were updated to the portable invocation. No experimental result values were edited.

EXP3 now contains final v3, with only private dependency paths and external-data paths adapted; historical JSON paths are sanitized. See `EXP3/CODE_MODIFICATIONS.md` relative to this provenance directory. Historical v1/v2 alternatives and their modification records were removed.
