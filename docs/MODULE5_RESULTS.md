# Module 5 verified result

**Status:** Real satellite inference and geospatial output generation complete; local accuracy validation blocked. These are exploratory model detections, not verified historical flood extents or forecasts.

- Model: corrected Radiance v2, pinned revision and checkpoint hash in `models/radiance/provenance.json`.
- Source: actual pre-flood 8 August and flood-period 20 August 2025 ascending Sentinel-1 RTC scenes.
- Result: `data/processed/module5/flood_probability.tif`, `flood_mask.tif`, `flood_polygons.geojson` (2 polygons). Valid focus pixels: 249,210. Detected pixels: 20,851 at 0.25 threshold.
- Reference: `reference_flood.tif`, `reference_water.tif`, `evaluation_mask.tif`. Formal scores remain null in `evaluation.json`.
- Baseline: `otsu_change_baseline.tif`, unsupervised VH Otsu with before/after darkening check.
- Maps: five PNGs under `results/module5/figures/`.
- API: `/satellite/status`, `/satellite/observations`, `/satellite/results`, `/satellite/results/{result_id}` and `/metrics`.

Validation command: `conda run --no-capture-output -n floodtwin python scripts/module5/validate.py`. Tests: `conda run --no-capture-output -n floodtwin python -m pytest backend/tests/test_satellite.py -q -p no:cacheprovider`.

The exact machine-readable run details, input hashes, acquisition times and uncertainty are in `inference_metadata.json`, `reference_metadata.json`, and `evaluation.json` in `data/processed/module5/`. Model scores have not been calibrated in Pakistan. The model input is RTC gamma0, unlike its sigma0 training input, and the UNOSAT package cannot establish a confirmed dry comparison area.
