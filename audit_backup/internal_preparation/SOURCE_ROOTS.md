# Source aliases

Aliases avoid publishing account-specific absolute paths. Resolve `Codex/` against the original workspace collection. The final package has no runtime dependence on these paths.

- `EXP1`: `Codex/2026-11-16/przygotuj-i-przetestuj-now-wersj-eksperymentu/outputs/experiment1_full`
- `EXP2`: `Codex/2026-11-17/files-pasted-by-the-user-instrukcja/outputs/exp2_baltic_v2`
- `EXP4`: `Codex/2026-11-21/p/outputs/exp4_ais_v2`
- `SUPP`: `Codex/2026-11-21/p/outputs/EXP4_SUPPLEMENTARY_DATA`
- `EXP1_STABILITY`: `Codex/2026-11-16/przygotuj-i-przetestuj-now-wersj-eksperymentu/outputs/experiment1_v6`
- `EXP1_WORK`: `Codex/2026-11-16/przygotuj-i-przetestuj-now-wersj-eksperymentu/work`
- `EXP4_WORK`: `Codex/2026-11-21/p/work`

The search covered the initially empty current workspace recursively, relevant neighboring Codex workspaces, and the publication-data directory referenced by their source code. Some unrelated older test directories returned access denied; they were not treated as inspected. The final manuscript was not located. The author subsequently supplied the final EXP3 v3 directory.

- `EXP3_V3`: author-supplied `Desktop/exp3_controlspace_v3` (account-specific prefix omitted).
