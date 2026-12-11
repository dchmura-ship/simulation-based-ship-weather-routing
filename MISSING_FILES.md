# Missing and deliberately withheld materials

## Release blockers

1. Final manuscript with table/figure numbers, author metadata and final protocol: not located. Older publication materials describe different studies and are not accepted as the requested manuscript.
2. Final EXP3 v3 has now been supplied and verified. Its large checkpoint database/evaluation journals and individual raw result exports remain deliberately excluded from this compact source package; see EXP3/MISSING_FILES.md.
3. Author-approved license and verified CITATION metadata: pending.
4. Exact raw and frozen case data with confirmed redistribution or an authorized access plan: withheld. Restoration paths/hashes are provided where located, but the public package cannot execute full experiments without them.
5. Final EXP1 standalone `experiment1_analysis` report generator: referenced by a work verification script but not located. Original full-run statistics/plotting and historical time-step routines are included; not every manuscript figure or sensitivity analysis can be certified.
6. Full EXP4 raw ledgers and large detailed supplementary CSVs: present at source, deliberately omitted from this compact code distribution. The complete original supplementary export is approximately 2.8 GB; EXP4's results tree is approximately 38.7 GB. Exact restoration is necessary for all checkpoint-level reanalysis, although the 4,881,000 checkpoint rows were independently counted here.
7. Standalone final EXP1 case-selection/reconstruction script and complete EXP2 historical environment lock: not established from located evidence.

## Known execution limitations

Windows application-control blocked netCDF4 in the available EXP4 Python environment. Simulation imports and NetCDF preparation are therefore unverified. EXP3 v3 retains original readiness/fingerprint gates; portable copies require genuine requalification before full execution. Cross-platform execution has not been tested; `msvcrt` and `winreg` are Windows-specific in parts of the original implementation.

The source inventories distinguish missing, intentionally excluded, and historical non-final material. An absent final implementation is not recreated from prose or development patch scripts.
