# Validation report

## Scope and outcomes

No optimizer, full experiment, trajectory simulation or expensive sensitivity campaign was executed. Original input/source files were read only. The following checks are distinct from the original historical validation evidence.

| Check | Outcome | Limit |
|---|---|---|
| Final-source provenance | EXP1 7/7, EXP2 16/16, EXP3 57/57, EXP4 9/9 hashes match original evidence | Full computation not repeated |
| Python syntax, JSON and CSV structure | Passed static validation | Does not execute algorithms |
| Configuration preservation | Numeric parameters retained; path-only edits documented | Final EXP3 v3 configuration included |
| EXP1 table reproduction | Both original tables match within 1e-12 from original JSON | CSV default parsing changed one Wilcoxon p-value |
| EXP2 primary inference | All primary result objects match within 1e-12 | Secondary/full map pipeline not rerun |
| EXP4 indicator unit check | Original 150 randomized 2D comparisons passed | Unit-test inputs, not new experiment data |
| EXP4 saved summary/figures | Rebuilt 32,460-record report and 13 figures without simulations | Not full supplementary/trajectory regeneration |
| EXP4 count checks | 32,460 raw filenames, metadata evaluation sum, 4,881,000 original convergence rows agree | Raw 38 GB payload not fully decoded here |
| Relative paths | Account-specific execution paths removed from copies; unresolved inputs documented | Requires specified working directories |
| Dependencies | Static import inventory and original constraints/locks included | NetCDF runtime import blocked by application-control policy |
| Full computation | Not performed | Not claimed reproducible |

The scientific-statistics validation environment was Python 3.14.7, NumPy 2.4.6, pandas 3.0.6, SciPy 1.18.1 and Matplotlib 3.11.2. It differs from EXP1's original environment. Tolerance-based agreement is reported explicitly, not described as bitwise reproduction. NetCDF4 failed with a host policy DLL-load error; this remains a documented limitation, not silently bypassed.

`tools/validate_repository.py` prints the final file counts and verifies the manifest on demand. `IMPORT_INVENTORY.json` lists imported modules per script. Historical Windows-specific `msvcrt`, `winreg`, ctypes resource reporting and private SciPy interpolation remain documented constraints. Original simulator tests were inspected but not launched.

New wrappers call original function definitions or the original reporting implementation. Early wrapper checks exposed two packaging issues: EXP4 indicator unit-test output needed an explicit local work directory, and EXP1 statistics needed original JSON precision. Those wrapper changes did not modify original algorithms or result tables. EXP1's CSV/JSON difference is preserved in the audit report.

Package integrity, privacy scan, final original-copy rehashes and archive CRC results are written to `PACKAGING_VALIDATION.json` alongside the ZIP archives. Raw-data distribution rights, final manuscript correspondence, final software licensing and full clean-environment installation remain release blockers.

Final bounded import checks passed for NumPy, pandas, SciPy, Matplotlib, pymoo, pyproj and xarray. netCDF4 failed. All four EXP4 rebuilt summary table files matched their historical counterparts within 1e-12. All 32 local HTML asset links resolved. The 13 PNG figures were visually reviewed together; no clipping was observed at overview scale. The email-pattern scan had one reviewed false positive (`normalized@np.array`); no unresolved credential/account-path flags remained. Binary NPZ controls were opened with pickle disabled and their numeric arrays inspected.

EXP3 v3 update: 900 optimization runs; 7,372,800 optimizer evaluations; 8,103,600 total recorded simulator calls. All 701,843 checkpoint payload hashes were verified read-only, as were 900 evaluation-journal counts/boundaries. A saved arrival-success inference and all 36 Holm adjustments passed. The large raw files were audited but are not included. Detailed evidence: `EXP3/audit/` and `EXP3/VALIDATION_REPORT.md`.
