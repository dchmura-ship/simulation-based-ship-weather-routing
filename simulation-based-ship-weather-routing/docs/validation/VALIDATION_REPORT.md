# Validation of the publication review copy

## Checks performed for this review

The checks below use saved data or static parsing. No optimizer, trajectory simulator, pilot, readiness test or historical trajectory replay was executed. Analysis commands were run in a disposable copy so that distributed evidence remained unchanged.

| Check | Result | Scope |
|---|---|---|
| Original-evidence count reconciliation | Passed | Original EXP1/EXP2 tables, EXP3 SQLite opened read-only, EXP4 supplementary metadata; 34,050 runs and 397,468,800 optimization evaluations |
| Packaged count utility | Passed | The same totals from packaged saved tables and EXP3 phase records |
| EXP1 saved statistics | Passed | Both original inferential tables at tolerance 1e-12; regenerated CSV files also byte-identical to earlier saved checks |
| EXP2 saved primary inference | Passed | All primary test objects at tolerance 1e-12; regenerated JSON byte-identical |
| EXP3 saved inference | Passed | One arrival-success comparison at tolerance 1e-10; all 36 Holm corrections at tolerance 1e-12 |
| EXP4 indicators | Passed | Original HV/IGD+ small unit checks; synthetic unit inputs only |
| EXP4 saved report | Passed | 32,460 original records, 13 figures; four regenerated statistical CSV files byte-identical to distributed outputs |
| Citation metadata | Passed with stated validation method | YAML parsed; every reached constraint in official CFF 1.2.0 schema checked by a bounded local evaluator; software authorship remains unconfirmed |

[SAVED_ANALYSIS_CHECKS.json](SAVED_ANALYSIS_CHECKS.json), [TABLE_COMPARISONS.json](TABLE_COMPARISONS.json) and [CITATION_VALIDATION.json](CITATION_VALIDATION.json) retain the results. The external final audit records the final static, manifest, archive and preservation checks after documentation changes.

The saved-analysis environment used the available Python 3.14.7 environment. Its success is not a clean installation test or evidence of complete historical environment identity. An attempt to obtain a general JSON Schema validation package failed because the package index could not be resolved; citation validation used the documented local schema evaluator instead of claiming a `cffconvert` run.

## Historical checks retained as evidence

Earlier preparation recorded matching original source/input hashes, all 701,843 EXP3 checkpoint payload hashes, boundaries/counts of 900 optimization journals, 2,320 saved EXP3 convergence checks and 4,881,000 EXP4 convergence rows. The original EXP4 audit reports 223 exact trajectory replays. These records remain useful provenance, but those full scans and simulations were not repeated as part of this lightweight publication review.

Historical EXP3 pilot/readiness reports in `EXP3_historical/` and `../provenance/EXP3/` refer to their original fingerprints and times. They must not be interpreted as validation of a new source/input/environment identity.

## Limits

Manuscript version 29 was unavailable, so its numbered figures, tables, captions, reported values and disclosures remain unchecked. Clean environment installation, exact external-input restoration, complete supplementary regeneration and independent full computation remain outstanding. These limitations are preserved in the README and reproducibility statement.

Static parsing, byte integrity and statistical consistency do not establish physical calibration, forecasting validity or navigation safety. Licensing and redistribution decisions require separate author review.
