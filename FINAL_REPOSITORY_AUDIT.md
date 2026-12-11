# Final repository audit

Review date: 2026-12-11 (Europe/Warsaw). Scope: manual publication-review preparation for *Simulation Modelling Practice and Theory* (Elsevier).

## Publication-readiness assessment

**Prepared for author review; not cleared for publication and not a complete manuscript audit.** The repository documentation, source mapping, citation proposal, licensing proposal, evidence organization and lightweight checks are prepared. The latest manuscript PDF was unavailable, so manuscript-text verification and numbered figure/table correspondence remain blocked. Software ownership/authorship, licence adoption, data rights and full computational reproducibility remain unresolved.

No commit, push, remote modification, Git-history rewrite, GitHub release or DOI creation was performed. No optimization or trajectory simulation was run. Existing `LICENSE` is byte-identical and no BSD grant was activated.

## Baseline and review delivery

The inspected public repository is [dchmura-ship/simulation-based-ship-weather-routing](https://github.com/dchmura-ship/simulation-based-ship-weather-routing), at initial commit `042441b86a78c87134e3ec1ac2ea0e926ef8eb3c`, tree `0fe5c871b33e4821d31d088fdf8319f79d2c0729`. The connector returned one branch (`main`), one root commit with no parents, and a non-truncated recursive tree of 614 files. A tag-ref request returned 404; no claim is made about deleted, inaccessible or unadvertised refs, forks or local reflogs.

Every committed blob was matched to the existing combined package: 119 exact matches and 495 matches after CRLF-to-LF normalization, with no other content differences. No named local Git checkout was located. Changes are therefore supplied as a separate review tree named `simulation-based-ship-weather-routing/`, based on that verified package, rather than applied to an unknown checkout. The remote repository was read only. The original workspace package and original research directories remain untouched.

The initial Git import normalized line endings, invalidating byte-level manifests and EXP4's saved-input checksum gate on an LF checkout. The review tree restores original packaged scientific bytes and adds `.gitattributes` (`* -text`) to preserve them. This is a byte-preservation correction, not an algorithm change. Applying only documentation changes to the old checkout will not restore those bytes; use the complete review tree after reviewing the file-disposition list.

Archive: `simulation-based-ship-weather-routing_REVIEW.zip`, 34,066,700 bytes, 613 files. SHA-256: `365d03da24cf7e70ebc188ead3d9c6293ecf387c40ade1eee06d804433ac2d4f`. All member hashes and ZIP CRCs passed.

## Files modified

35 existing paths were modified in the review tree. Changes are documentation, citation/integrity infrastructure, or the HTML report's link to its retained canonical run table. Experimental Python, PowerShell, numerical arrays, execution configurations, requirement files and retained numerical results are unchanged. 530 protected scientific files were compared byte-for-byte successfully. See `audit_backup/scientific_preservation.json`.

- `.gitignore`
- `CITATION.cff`
- `DATA_AVAILABILITY.md`
- `EXP1/analysis/README.md`
- `EXP1/cases/README.md`
- `EXP1/configs/README.md`
- `EXP1/README.md`
- `EXP1/tests/README.md`
- `EXP1/visualization/README.md`
- `EXP2/analysis/README.md`
- `EXP2/cases/README.md`
- `EXP2/configs/README.md`
- `EXP2/README.md`
- `EXP2/tests/README.md`
- `EXP2/visualization/README.md`
- `EXP3/analysis/README.md`
- `EXP3/cases/README.md`
- `EXP3/configs/README.md`
- `EXP3/DATA_AVAILABILITY.md`
- `EXP3/README.md`
- `EXP3/tests/README.md`
- `EXP3/visualization/README.md`
- `EXP4/analysis/README.md`
- `EXP4/cases/README.md`
- `EXP4/configs/README.md`
- `EXP4/README.md`
- `EXP4/results_summary/rebuilt_report/README_EN.txt`
- `EXP4/results_summary/rebuilt_report/report.html`
- `EXP4/tests/README.md`
- `EXP4/visualization/README.md`
- `README.md`
- `REPOSITORY_MANIFEST.csv`
- `REPRODUCIBILITY.md`
- `SHA256SUMS.txt`
- `tools/validate_repository.py`

## Files added

43 new paths include the professional documentation, BSD proposal, dependency metadata, provenance mapping, count utility and validation evidence. Root manifests/checksums are regenerated after all changes. The complete before/after hashes are in `audit_backup/file_changes.csv`.

- `.gitattributes`
- `docs/ATTRIBUTION_AND_AI_USE.md`
- `docs/data/ENVIRONMENTAL_INPUT_METADATA.json`
- `docs/data/REQUIRED_EXTERNAL_FILES.json`
- `docs/licensing/BSD-3-Clause.PROPOSED.txt`
- `docs/licensing/DEPENDENCIES.md`
- `docs/licensing/DEPENDENCY_METADATA.json`
- `docs/MANUSCRIPT_MAPPING.md`
- `docs/provenance/CODE_MODIFICATIONS.json`
- `docs/provenance/CODE_MODIFICATIONS.md`
- `docs/provenance/EXCLUSION_SUMMARY.csv`
- `docs/provenance/EXP3/CODE_MODIFICATIONS.md`
- `docs/provenance/EXP3/COUNT_AND_CHECKPOINT_AUDIT.json`
- `docs/provenance/EXP3/historical_readiness.json`
- `docs/provenance/EXP3/original/ais_archives.json`
- `docs/provenance/EXP3/original/cohort_requalification.json`
- `docs/provenance/EXP3/original/design_ais.json`
- `docs/provenance/EXP3/original/environment.json`
- `docs/provenance/EXP3/original/summary.json`
- `docs/provenance/EXP3/SOURCE_PROVENANCE_CHECKS.json`
- `docs/provenance/PUBLICATION_SOURCE_MAPPING.csv`
- `docs/provenance/README.md`
- `docs/provenance/SOURCE_PROVENANCE_CHECKS.json`
- `docs/README.md`
- `docs/RESULT_ARTIFACT_INDEX.csv`
- `docs/validation/CITATION_VALIDATION.json`
- `docs/validation/COUNT_EVIDENCE.json`
- `docs/validation/COUNT_RECONCILIATION.md`
- `docs/validation/EXP3_historical/budget_design.json`
- `docs/validation/EXP3_historical/budget_extension_rule.json`
- `docs/validation/EXP3_historical/delivery_check.json`
- `docs/validation/EXP3_historical/engine_benchmark.json`
- `docs/validation/EXP3_historical/independent_oracle.json`
- `docs/validation/EXP3_historical/old_frozen_regression.json`
- `docs/validation/EXP3_historical/pipeline_complete.json`
- `docs/validation/EXP3_historical/resume_integration.json`
- `docs/validation/EXP3_historical/tests.json`
- `docs/validation/EXP3_historical/timing.json`
- `docs/validation/MISSING_FILES.md`
- `docs/validation/SAVED_ANALYSIS_CHECKS.json`
- `docs/validation/TABLE_COMPARISONS.json`
- `docs/validation/VALIDATION_REPORT.md`
- `tools/verify_counts.py`

## Files relocated and preserved

The full original 614-file package is retained in `audit_backup/original_repository_snapshot.zip` outside the proposed public tree. Complete file-by-file dispositions are in `audit_backup/original_file_dispositions.csv`; exact relocation destinations and hashes are in `audit_backup/relocations.json`.

Scientifically useful input metadata moved to `docs/data/`; source identity and portability records moved to `docs/provenance/`; historical EXP3 numerical/readiness validation moved to `docs/validation/EXP3_historical/` and `docs/provenance/EXP3/`. Historical source modules with audit-related names remain in place because they are functional scientific code.

Pure preparation reports, old package manifests/checksum lists, local-source inventories and superseded narrative audits moved to `audit_backup/internal_preparation/`. Original full source/exclusion mappings remain there; the public tree retains current included-source mapping and summarized exclusion reasons. Duplicate EXP1/EXP2 recomputed statistics and EXP4's redundant `rebuilt_report/runs.csv` were moved outside the public tree; the canonical run table remains in `EXP4/src/audit_full/runs_checked.csv`. Identical helper scripts belonging to separate historical study layouts were retained to preserve their functional context.

No original audit evidence was destroyed. The backup contains local inventories and should not be published without a separate review.

## Validation results

- `tools/verify_counts.py`: exit 0; 0.375 s.
- `EXP1/analysis/reproduce_statistics.py`: exit 0; 3.593 s.
- `EXP2/analysis/reproduce_statistics.py`: exit 0; 0.938 s.
- `EXP3/analysis/check_saved_statistics.py`: exit 0; 1.140 s.
- `EXP4/tests/check_indicators.py`: exit 0; 0.875 s.
- `EXP4/visualization/rebuild_saved_report.py`: exit 0; 7.079 s.
- Static validation: passed; 72 Python AST parses, 62 JSON documents, 386 CSV files, 611 manifest entries; no reported errors.
- All Markdown local links resolve. Retained source mappings resolve and their current hashes are refreshed.
- Seven regenerated statistics outputs are byte-identical to earlier saved outputs, including four EXP4 report tables. EXP4 generated 13 PNG/PDF figure pairs in the disposable test copy.
- Citation YAML parsed and every reached assertion in the official CFF 1.2.0 schema passed a bounded local evaluator. This was not a `cffconvert` run. Installing a general validator failed because PyPI name resolution was unavailable; the failed attempt did not change experiment environments.
- Available analysis environment: Python 3.14.7, NumPy 2.4.6, pandas 3.0.6, SciPy 1.18.1, Matplotlib 3.11.2. This is not a clean-install or complete historical-environment test.
- No original result file was overwritten by a test. Test outputs remain under the external work directory; the distributed original scientific payload was compared separately.

The previous audit's 701,843 EXP3 payload hashes, 900 journal checks, 2,320 saved convergence checks and 4,881,000 EXP4 convergence-row checks are retained as historical evidence, not re-labelled as repeated in this review. The recorded 223 EXP4 trajectory replays were not rerun.

## Manuscript consistency

| Experiment | Confirmed runs | Confirmed optimization evaluations |
|---|---:|---:|
| EXP1 | 90 | 216,000 |
| EXP2 | 600 | 360,000 |
| EXP3 | 900 | 7,372,800 |
| EXP4 | 32,460 | 389,520,000 |
| Total | 34,050 | 397,468,800 |

The current requested totals agree with original evidence. The earlier preparation's 33,990-run total was 60 too low; a stale 'not verified' evaluation row remained after the final EXP3 merge. Both documentation discrepancies are explicitly recorded and corrected, without changing scientific evidence. The evaluation total excludes Monte Carlo, diagnostics and post-optimization calls and must not be described as every trajectory simulation.

The exact requested version 29 PDF was not found in the repository, attachments, Desktop, Documents, Downloads or OneDrive searches. Some unrelated historical test directories denied access and were not claimed as searched. No older manuscript was silently substituted. `docs/RESULT_ARTIFACT_INDEX.csv` inventories 439 saved result artifacts; `docs/MANUSCRIPT_MAPPING.md` records experiment/script/output associations and the unverified numbering. Every manuscript figure/table, caption, numerical value, acceptance statement and AI-use declaration still requires direct PDF inspection. The current journal guide URL was queried but was inaccessible through the web tool; journal-specific checklist compliance is not certified.

## Credentials, personal information and Git history

All UTF-8 repository contents were pattern-scanned; PDF text/metadata, PNG metadata and NPZ arrays were inspected. No credential/private-key/API-token candidate or account-specific absolute path was detected. No raw NetCDF, raw AIS archives, vendor binaries, temporary files or embedded PDF attachments were identified in the public payload. This is a bounded scan, not proof that all conceivable sensitive content is absent.

One historical relative workspace alias remains in `EXP3/results_summary/config.json` (`exp2_prepared`). It was deliberately preserved to avoid changing archived configuration evidence; runtime configuration is portable. Unnecessary local directory inventories were moved outside the public tree. MMSI-derived identifiers remain in scientific summaries, are not anonymous, and require author review. Provider service-contact metadata is attribution, not a credential.

The single accessible commit was reviewed through its full tree and content equivalence to the scanned package. Its author/committer metadata includes an institutional email address. Confirm that this contact attribution and retained MMSI-derived data are suitable for publication. No specific exposed secret requiring rotation was found. If authors decide that retained identifiers, historical aliases or commit contact metadata must be removed from existing history, plan that cleanup explicitly; changing the working tree alone will not erase the initial commit. No history cleanup was performed or silently recommended as mandatory in the absence of such a decision.

## Licensing and attribution

The existing pending-approval `LICENSE` remains byte-identical. `docs/licensing/BSD-3-Clause.PROPOSED.txt` contains an explicitly non-operative BSD proposal with unconfirmed ownership/year fields. Software authorship and institutional rights must be verified before approval. `CITATION.cff` contains Dominik Chmura and Rafał Dreżewski with AGH University of Krakow, but does not assert confirmed software authorship, DOI, ORCID, publication/release date or acceptance status.

All declared requirements and the transitive dependencies visible in available installed metadata were inventoried. Exact historical dependency closure is incomplete, especially for EXP2's broad constraints and mismatched EXP1/EXP3 artifacts. Native/bundled-library rights are not fully established by Python metadata. Material review items are [moocore LGPL-2.1-or-later](https://github.com/multi-objective/moocore/blob/main/LICENSE), [pymoo Apache-2.0](https://github.com/the-dual-space/pymoo/blob/main/LICENSE), certifi MPL-2.0, llvmlite/LLVM exceptions and [proprietary Microsoft runtime distribution](https://pypi.org/project/msvc-runtime/14.51.36231/). No vendor binaries are included. A proposed BSD grant cannot replace third-party notices or binary-distribution obligations. No concrete incompatibility was established for author-owned source alone; this is not licence clearance.

Specific historical AIS/CMEMS/ERA5 extract redistribution, derived identifiers and required provider attribution remain subject to author review. Copernicus Marine citation guidance was checked; exact acquisition terms and original request/version records are not fully established. Existing attribution is retained; `docs/ATTRIBUTION_AND_AI_USE.md` discloses AI-assisted repository preparation without inventing a research/manuscript AI-use history.

## Remaining scientific limitations and release blockers

1. Supply and inspect manuscript version 29; complete every numbered figure/table association and verify captions, values, wording and disclosures.
2. Confirm software contributors/authorship, copyright ownership and institutional rights; explicitly approve the license proposal before activating it.
3. Confirm external-data and derived-identifier distribution rights and required attribution; arrange access to exact historical inputs.
4. Recover omitted raw ledgers for complete reanalysis; establish missing final EXP1 selection provenance and complete historical dependency evidence where possible.
5. Test clean installation and simulator imports in a compatible environment. Do not claim independent full reproduction on the basis of these saved-result checks.
6. Preserve statistical units and conditional feasibility restrictions; do not infer real-vessel calibration, navigation safety or general optimizer superiority.
7. Review the initial-commit line-ending/hash issue and manual file-disposition list before updating the Git checkout. Decide whether any historical identifiers/contact metadata require separately authorized history cleanup.

## Manual review and application

Review the tree and archive, compare `audit_backup/file_changes.csv` and `relocations.json`, and apply the reviewed payload to a separate checkout of the recorded base commit. Reconcile any subsequent upstream changes first. Apply relocations/removals according to the disposition list rather than merely copying new files over the old root. Preserve the `.git` directory of the real checkout; this review archive contains no Git database. Run `python tools/validate_repository.py` and `python tools/verify_counts.py` after application, ensuring Git retains the exact original payload bytes. Do not publish `audit_backup/` or this internal report as repository content by accident. All commits, pushes, releases, DOI actions and any history cleanup remain manual author decisions.
