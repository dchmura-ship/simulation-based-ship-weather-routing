# Data availability

## Distributed evidence

The repository contains author-generated numerical summaries, selected figures, experimental source code, configurations and provenance for EXP1-EXP4. It does not contain raw AIS archives, selected AIS position tracks, NetCDF forcing cubes, environmental caches or original frozen AIS-derived case manifests. The large EXP3 checkpoint/evaluation/Monte Carlo ledgers and EXP4 raw run/checkpoint exports remain outside this compact distribution.

MMSI-derived case keys and vessel identifiers remain in derived tables because they define pairing and statistical grouping. These identifiers are not anonymous. Provider contact metadata are retained for attribution; no vessel contact records are intentionally included. Authors must confirm the suitability of distributing these derived identifiers and associated results.

The input inventory in [docs/data/REQUIRED_EXTERNAL_FILES.json](docs/data/REQUIRED_EXTERNAL_FILES.json) and experiment-specific case inventories records known restoration paths and hashes. [Source provenance](docs/provenance/README.md) distinguishes historical source identities from the distributed copies. No unavailable input has been replaced with invented data.

## Access and terms

Provider access does not by itself establish the rights to redistribute the particular historical extracts. The [Danish AIS policy](https://www.dma.dk/safety-at-sea/navigational-information/ais-data/ais-data-management-policy), [Copernicus Marine licence and citation guidance](https://help.marine.copernicus.eu/en/articles/4444611-citing-copernicus-marine-products-and-services) and the applicable ERA5 catalogue terms must be recorded for the acquired versions. Copernicus Marine guidance requires appropriate credit and product citation; product DOI and dataset identifier serve different purposes. The software-license proposal does not apply to third-party data.

Exact input recovery and permission for redistributing the historical extracts have not been independently demonstrated. Provider revisions, retrieval requests and original acquisition dates must be established from the authors' records. The following instructions identify sources and expected placement, not a verified byte-identical downloader.

## Providers and retrieval


- Danish Maritime Authority historical AIS: [official AIS download page](https://www.dma.dk/safety-at-sea/navigational-information/ais-data) and [data-management policy](https://www.dma.dk/safety-at-sea/navigational-information/ais-data/ais-data-management-policy). The official page provides historical zipped CSV downloads. Free access alone is not taken here as confirmation of permission for this redistribution. Retrieve the original February 2026 archive(s), keep CSV names and timestamps, and confirm the applicable terms with the provider.
- CMEMS Baltic currents: [Baltic Sea Physics Analysis and Forecast](https://data.marine.copernicus.eu/product/BALTICSEA_ANALYSISFORECAST_PHY_003_006/services), DOI 10.48670/moi-00010. Source filenames identify `cmems_mod_bal_phy_anfc_PT1H-i`. Use the product's subset interface or official toolbox to request the original hourly surface `uo` and `vo` fields. Confirm dataset version and license through the product catalogue; filename timestamps do not identify a reproducible service revision by themselves.
- CMEMS waves: hourly dataset stem `cmems_mod_bal_wav_anfc_PT1H-i`. Locate that exact dataset in the [Copernicus Marine catalogue](https://data.marine.copernicus.eu/products). EXP1/EXP2 require `VHM0`; EXP4 also reads `VMDR` and `VTM10`. Preserve direction conventions and missing-data values. Exact historical revision and redistribution authorization remain unconfirmed.
- ERA5: [ERA5 hourly data on single levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels), dataset identifier `reanalysis-era5-single-levels`, DOI 10.24381/cds.adbb2d47. Obtain hourly 10 m eastward/northward wind (`u10`, `v10`) for the historical extent and period. Verify current catalogue terms and the original acquisition record. Do not place an API key in the repository. EXP4 uses ERA5 for characterization, not direct wind forcing in its trajectory equations.

These are source-discovery/download instructions, not a validated script for restoring the exact historical bytes. Requests and provider versions were not fully archived. Analysis/forecast products may not retain the old revision indefinitely. Authors must preserve or arrange authorized access to exact originals and compare the recorded hashes.

## Coverage and variables

The frozen EXP4 AIS selection is 2026-02-01 00:00 UTC through 2026-02-08 00:00 UTC, longitude 14.05–19.95° E and latitude 53.05–56.95° N, with 12 cases from 7 vessels. Its saved environment cache covers 2026-02-01 00:00 UTC through 2026-02-10 23:00 UTC; grid bounds are approximately 14–20° E, 53–57° N. Exact saved coordinate extrema, units and source filenames appear in `docs/data/ENVIRONMENTAL_INPUT_METADATA.json`. These are grid bounds, not a guaranteed wet-cell footprint. Metadata came from the saved cache; raw NetCDF import was blocked during this audit.

EXP1/EXP2 use the earlier named Baltic files `cmems_mod_bal_wav_anfc_PT1H-i_1776258766392.nc` and `cmems_mod_bal_phy_anfc_PT1H-i_1776255685064.nc`. The source-linked EXP1 configuration preserves their hashes. Exact time/space coverage must be verified from these original files before reanalysis; do not silently substitute the later EXP4 grids. Final EXP3 v3 uses the later 179515... extracts; exact names, variables, restoration paths and historical hashes are documented in EXP3/DATA_AVAILABILITY.md and docs/provenance/EXP3/.

AIS preprocessing requires UTC timestamp, MMSI, latitude, longitude, SOG, COG and vessel-type fields, using the original CSV headers. Use original filters and parameters; do not round coordinates, interpolate missing forcing differently, or alter the case-selection seed. EXP2 `exp2/data.py` contains original selection/preparation; EXP4 `prepare_ais.py` and `environment.py` preserve its filtering, selection, mask construction, float32 cache and interpolation preparation. EXP1's frozen case was located but a standalone final case-selection procedure was not established.

## Expected placement

EXP1: restore `case.json` and `selected_ais.csv` beside `src/run_full.py`; place the two original NetCDF files under `EXP1/src/data/external/environment/`, or set `SIMPAT_ENV_DIR`. `SIMPAT_AIS_DIR` configures the raw archive directory for the original audit tool.

EXP2: restore `EXP2/src/prepared/` using the input inventory, or rebuild it from independently acquired originals with `python main.py prepare` from `EXP2/src`. Place NetCDF under `src/data/external/environment/` and AIS under `src/data/external/ais/`. Rebuilt manifests must be compared with the historical checksum before claiming identity.

EXP3: final controlspace v3 is included. Restore external inputs and original prepared cases according to EXP3/DATA_AVAILABILITY.md and EXP3/cases/REQUIRED_INPUTS.json. The relative exp2_prepared dependency is explicit and does not silently use the EXP2 directory.

EXP4: from `EXP4/src`, the configuration expects:

```text
data/external/
    AIS DANISH DK/                     # original zipped CSV archives
    Dane ERA5 CEMES/
        CEMES/                        # exactly one current NetCDF
        CEMES - 2/                    # exactly one wave NetCDF
        ERA5/                         # exactly one wind NetCDF
```

`python experiment.py prepare` creates `cache/environment/` and `data/manifest.json`/`data/tracks.json`. It can process approximately 108 million AIS rows and is not a lightweight check. Restoration of original prepared inputs requires authorized access; the archive contains no credential or automatic downloader. The first experiment's and EXP4's historical file layouts must not be conflated.
