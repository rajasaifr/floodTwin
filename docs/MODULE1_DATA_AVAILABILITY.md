# Module 1 — data availability and provenance

The machine-readable inventory is [`data/module1/source_inventory.json`](../data/module1/source_inventory.json). Small derived summaries, the selected boundary and Module 1 maps can be versioned; raw downloaded sources remain ignored by Git and can be reacquired by the scripts. No satellite raster or flood simulation output was downloaded or generated.

| Source | Checked result | Local product / access |
|---|---|---|
| [UNOSAT product 4175](https://unosat.org/products/4175) | **Downloaded:** public 2,656,300-byte SHP ZIP, 16 and 20 August flood polygons, WGS84; SHA-256 in inventory. Product map published 21 August 2025. | `data/reference/unosat_4175/`; no account needed |
| [OpenStreetMap Pakistan / Geofabrik](https://download.geofabrik.de/asia/pakistan.html) | **Downloaded:** three small current OSM API extracts, with roads, building footprints, amenities and waterways. Current OSM, not a 2025 snapshot. | `data/module1/osm/{A,B,C}/`; ODbL; © OpenStreetMap contributors |
| [Copernicus DEM GLO-30 catalog](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_DEM_GLO30_2024_1) | **Metadata checked.** The exact Earth Engine `2024_1` raster was not accessed. | Earth Engine project/account may be needed for future pixel access |
| [Copernicus DEM GLO-30 Public COG](https://registry.opendata.aws/copernicus-dem/) | **Remote preview verified:** 100% valid pixels in each candidate and recorded min/max. This AWS public COG is the **2021 release**, not the catalog's `2024_1` version. No whole tile retained. | `data/module1/dem_coverage.json`; geographic CRS EPSG:4326, ~1 arc-second (~30 m), EGM2008 vertical datum, DSM |
| [Sentinel-1 GRD catalog](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S1_GRD) / [ASF scene search](https://api.daac.asf.alaska.edu/services/search/param) | **Metadata checked:** four IW GRD HD VV+VH scenes intersect each window between 5 and 25 August: 8 Aug 13:13 UTC ascending, 9 Aug 01:15 UTC descending, 20 Aug 13:13 UTC ascending, 21 Aug 01:15 UTC descending. No SAR pixels downloaded. | `data/module1/sentinel1_coverage.json` |
| [FFD/PMD 2025 bulletin archive](https://ffd.pmd.gov.pk/bulletins/archive?year=2025&page=2) | **Downloaded:** six official PDFs with observed Kabul River flow at Nowshera at 06:00 PST, 16–21 August 2025. Reported units: thousands of cusecs. | `data/reference/ffd_2025/`, extracted observations in `data/module1/ffd_nowshera_observations.csv` |
| [Open-Meteo flood API](https://open-meteo.com/en/docs/flood-api) | **Queried:** GloFAS modeled daily discharge near Nowshera, 16–21 August 2025, m³/s. Returned grid point and actual values retained. These are not gauge observations. | `data/module1/river_data.json` |

UNOSAT's 20 August scene is **Sentinel-2 at 08:35 UTC / 13:35 local**; 16 August flood mapping used HJ-2B. The 20 August Sentinel-1 ascending acquisition at 13:13 UTC is approximately 4 h 38 min after the UNOSAT Sentinel-2 acquisition, and therefore is not a same-time image. The product describes its interpretation as **preliminary and not field validated**. The product has separate *FloodExtent* and *WaterExtent* files; area metrics use only FloodExtent. Polygon intersection with a candidate verifies geographic overlap, not measured local water depth.

FFD's observed Nowshera inflows on 16, 17, 18, 19, 20 and 21 August were **109.9, 54.8, 51.1, 59.8, 42.2 and 42.2 thousand cusecs** respectively. They are daily 06:00 PST snapshots, not an hourly hydrograph. Conversion in the CSV uses 1 thousand cusecs = 28.316846592 m³/s. The FFD bulletins do not give a local stage time series, a rating curve, a clearly georeferenced gauge point, or a downstream water-level condition. Modeled GloFAS discharge cannot fill those gaps without evaluation.

## Missing or unverified before hydraulic simulation

- Observed water-level hydrograph, station datum and stage-discharge relationship at Nowshera.
- Continuous upstream discharge and downstream stage forcing, plus a computational domain that does not cut through the area of interest.
- Channel bathymetry, embankment/drainage details, local vertical datum checks and terrain correction.
- A more complete building/facility inventory and, ideally, a 2025-era road snapshot.
- A direct check of the exact Earth Engine `COPERNICUS_DEM_GLO30_2024_1` raster if that version is required.

## Reproduce on Windows

From `E:\ALI\floodTwin` in the `floodtwin` Conda environment:

```powershell
python scripts/module1/download_flood_extent.py
python scripts/module1/fetch_osm_data.py
python scripts/module1/check_dem_coverage.py
python scripts/module1/check_sentinel_coverage.py
python scripts/module1/investigate_river_data.py
python scripts/module1/generate_candidates.py
python scripts/module1/score_candidates.py
python scripts/module1/select_study_area.py
python scripts/module1/generate_maps.py
python scripts/module1/build_source_inventory.py
python scripts/module1/validate_study_area.py
```

`fetch_osm_data.py` and `download_flood_extent.py` reuse cached downloads. OSM can be refreshed deliberately with `--refresh`; the script also refetches automatically when a candidate bbox changes. The DEM script reads narrow remote COG windows; network access is required when rerunning. The FFD parser uses `pypdf==6.21.1`, now recorded in `environment.yml`.
