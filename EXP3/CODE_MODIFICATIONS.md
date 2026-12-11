# Modifications to copies

- `EXP3/src/bootstrap_local.py`: remove private external-workspace and omitted vendor dependency search paths; use a conventional installed environment.
- `EXP3/src/config.json`: replace external-data absolute paths with relative paths. All numerical parameters, seeds/namespaces, budgets and criteria remain unchanged.
- JSON audit/results metadata: remove private absolute account paths; preserve recorded scientific values and historical fingerprints. Sanitized metadata are not represented as byte-identical originals.
- New English documentation, checksum validator and saved-statistics wrapper are packaging infrastructure. The statistics wrapper executes original function definitions without importing simulation entry points.

All other copied source modules are byte-identical originals. No optimizer, solver or scientific formula was rewritten. No original file was modified. Hashes and exact inclusion paths are in the mapping and manifest.
