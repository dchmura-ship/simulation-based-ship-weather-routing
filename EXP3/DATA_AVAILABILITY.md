# External data and original results

No raw AIS records or CMEMS/ERA5 arrays are included: redistribution permission for the specific historical extracts was not established. Restore original prepared files under `EXP3/src/prepared/` using `EXP3/cases/REQUIRED_INPUTS.json`. Dataset names, hashes, variables, coordinates and UTC coverage are retained in `audit/original/environment.json`, `audit/original/ais_archives.json` and `EXP3/results_summary/provenance.json`.

Sources: Danish Maritime Authority historical AIS; Copernicus Marine Baltic hourly currents/waves; ERA5 hourly single levels. AIS dates are 2026-02-01 through 2026-02-07. Required files are `cmems_mod_bal_phy_anfc_PT1H-i_1795154656764.nc` (uo/vo), `cmems_mod_bal_wav_anfc_PT1H-i_1795154957994.nc` (VHM0/VMDR/VTM10), and `bbd3f2bc0f51c4e6758e68bf82a17887.nc` (u10/v10). Exact original hashes matter; a similar later dataset is not a substitute. Retrieve through the official provider catalogues after checking applicable terms; acquisition of byte-identical historic forecast extracts has not been verified.

Relative directories, from `EXP3/src`: `data/external/environment/`, `data/external/ais/`, and `data/external/exp2_prepared/`. Original preparation/audit code is retained. The final v3 dependency on prepared cohort inputs is explicit, not silently taken from a different workspace.

Large original results remain in the author-supplied `exp3_controlspace_v3/runs/full/`: checkpoint SQLite, evaluations/*.jsonl, large raw tables and all plots. Restore those separately for complete reanalysis; this compact source archive intentionally does not duplicate them. Technical MMSI-derived case keys are retained in summary tables for scientific grouping, without raw AIS messages or vessel contact data.
