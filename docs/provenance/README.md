# Scientific provenance

The source trees correspond to EXP1 full_1, EXP2 Baltic v2, EXP3 controlspace v3 and EXP4 result identity `2d0b83f090a8`. Source hashes, saved-run identities, input hashes and historical validation reports are evidence of the original calculations, not a claim that the current machine reproduced them.

`SOURCE_PROVENANCE_CHECKS.json` retains the previous original-source hash comparisons. `CODE_MODIFICATIONS.md` and `.json` retain earlier portability/sanitization changes. `PUBLICATION_SOURCE_MAPPING.csv` maps included source artifacts to their current public locations and hashes. Complete earlier local-file inventories and every pre-edit file are preserved in an external author backup; they are not required runtime inputs.

The initial Git commit contains the same 614 files as the earlier combined package, with 495 files converted from CRLF to LF and 119 byte-identical. Scientific payload bytes in this review are restored from the original combined package and protected by `.gitattributes`. This corrects hash instability without changing algorithm text or numerical values.

EXP3 historical readiness reports describe the original validated execution identity only. They are not transferable authorizations to start or resume calculations in a changed environment. Files describing pilot readiness can correctly state `full_started: false`; final completed-run evidence resides in the final summaries and count/checkpoint audit.

Public documentation is reorganized under `docs/`. Scientific source modules, runtime dependencies and numerical result tables remain at their functional locations. Identical historical-version helper scripts are retained because removing them would break the archived study layout. Duplicate preparation outputs are retained outside the public tree.

The saved `EXP3/results_summary/config.json` retains one historical relative workspace alias for `exp2_prepared`. It has no account-specific absolute prefix and is preserved verbatim as configuration evidence. Actual execution uses the portable `EXP3/src/config.json`; users should follow the data-restoration instructions rather than execute the archived path. This deliberate preservation exception is identified in the external security review.
