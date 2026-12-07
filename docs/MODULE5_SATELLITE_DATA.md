# Module 5 satellite data

The unchanged Module 1 focus boundary is `data/study_area.geojson`. The cached source rasters are two-band VV/VH, 10 m, EPSG:32642 GeoTIFFs. `data/raw/module5/sentinel1_metadata.json` records scene IDs, acquisition times, relative orbit 173, ascending pass, checksums, valid pixels and original STAC/asset URLs.

| Scene | Acquisition (UTC) | Local file | Source |
|---|---|---|---|
| Before flood | 2025-08-08 13:13:30 | `data/raw/module5/sentinel1_preflood.tif` | [Microsoft Planetary Computer Sentinel-1 RTC](https://planetarycomputer.microsoft.com/dataset/sentinel-1-rtc) |
| During flood | 2025-08-20 13:13:30 | `data/raw/module5/sentinel1_flood.tif` | Same collection |

Both were downloaded as windowed pixels from actual Sentinel-1 RTC scenes, not fabricated or median August composites. Source linear RTC gamma0 was converted to dB with `10*log10`. This differs from the Earth Engine GRD sigma0 dB domain used to train Radiance. The local images contain 249,210 valid focus pixels each. The source scene hashes are checked by `scripts/module5/validate.py`.

The [UNOSAT assessment](https://unosat.org/products/4175) provides dated preliminary flood and water polygons. The local 20 August Sentinel-2 layers were rasterized to the SAR grid as `reference_flood.tif` and `reference_water.tif`. UNOSAT's optical acquisition was about 08:35 UTC, about 4 h 38 min before the SAR scene. Its available GIS package has no confirmed analysis coverage polygon for this date. Outside its flood polygons is **unknown**, not confirmed dry. `evaluation_mask.tif` therefore contains no pixels eligible for formal confusion-matrix scoring. The reference notes say it has not yet been field validated.

Inspect cached provenance with `conda run --no-capture-output -n floodtwin python scripts/module5/inspect_sources.py`. Reacquisition, if needed, is in `scripts/module5/prepare_sentinel.py`; it requires network access. No new download is needed for the current products.
