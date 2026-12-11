# Validation

- 57/57 non-vendor original provenance files match historical hashes.
- 701,843 original checkpoint payload hashes independently verified; no mismatch.
- 900 runs Ă— 8,192 evaluations = 7,372,800 optimizer calls; total recorded simulator calls 8,103,600.
- 900 original evaluation journals counted and boundary indices checked; 7,372,800 rows. Journals are not included in the compact archive.
- Saved numerical-convergence report: 2,320/2,320 passing; no simulation rerun.
- Original saved arrival-success comparison reproduced to 1e-10 tolerance; all 36 Holm corrections checked to 1e-12. This is a bounded statistics-only check, not every analysis endpoint.
- Python syntax, JSON/CSV headers, account-path/credential marker scan, copied-file hashes and archive CRC/SHA-256 are checked during packaging.

No optimization or trajectory simulation was run. Existing source modules, summaries and three overview plots are included; not all individual figures were visually reviewed. Full clean-environment installation and runtime/simulation imports remain unverified. The statistics-only check used an available Python 3.14 environment, distinct from the original locked environment. No claim of full computational reproduction is made.
