# Module 11 integration tests and verification

Verified on 26 October 2026 in Windows PowerShell using Python 3.11.17, Vite 6.4.4, MapLibre GL JS 6.15.0 and headless Microsoft Edge via Playwright.

## Test commands

From the repository root:

```powershell
& 'C:\Users\ALI\miniforge3\envs\floodtwin\python.exe' -m pytest backend/tests -q -p no:cacheprovider
& 'C:\Users\ALI\miniforge3\envs\floodtwin\python.exe' scripts/check_environment.py
& 'C:\Users\ALI\miniforge3\envs\floodtwin\python.exe' scripts/module11/validate.py
```

From `frontend`:

```powershell
& 'C:\Program Files\nodejs\npm.cmd' run build
& 'C:\Program Files\nodejs\npm.cmd' run test:browser
```

The browser test requires the backend on `http://127.0.0.1:8000` and Vite on `http://127.0.0.1:5173`. It uses the installed Microsoft Edge headless executable. It exercises actual map loading, selected real layers, Sentinel-1 VV raster, model score switching, infrastructure values, a real cautious route, limited-resource saved results, artificial SFINCS frames, barrier difference, conservative policy selection, timeline playback, mobile navigation, and mocked chat success/error rendering. Chat mocks are limited to UI handling; live tool verification is recorded separately.

## Results

- Backend suite: 70 PASS after adding a mocked Gemini multi-turn regression test. Three Module 11 tests check bounded WGS84 GeoJSON, raster PNG and metadata alignment, saved NetCDF frames, artificial classification, and invalid requests.
- Frontend production TypeScript/build: PASS. Vite reports one non-fatal large-chunk warning (1.63 MB JS / 461 KB gzip).
- Headless Edge browser workflow: PASS, with no page exceptions or unexpected failed backend requests. The checks are saved in `results/module11/browser_test_results.json`. The overview screenshot is in `results/module11/dashboard_overview.png`.
- Module 5-10 validators: PASS. Their documented scientific limitations remain.
- Gemini: all nine tools have at least one live call (Module 10 impact plus eight Module 11 tools). All eight Module 11 calls passed validation of function name, arguments, local dispatch, source, warnings and final response. The first live multi-turn attempt reached HTTP 429. A later retry passed with the same conversation ID, source evidence and uncertainty warnings. The first successful retry exposed wrong tool selection for a road question; specific tool descriptions were added, and one targeted live two-turn check then correctly selected `analyze_flood_impact` followed by `get_project_status`. A mocked Gemini two-turn test also passes. These samples do not measure general model tool-selection accuracy.

This verifies a research demonstration workflow, not a field operational system or historical flood reconstruction.

Module 11 validator: PASS across 23 cached checks; machine-readable results are in `results/module11/validation.json`. The environment checker reported zero failed checks. The production bundle contains no backend API-key variable references.
