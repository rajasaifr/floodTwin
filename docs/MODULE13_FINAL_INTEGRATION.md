# Module 13 final integration

FloodTwin is a local research demonstration for Nowshera. The dashboard combines the dated 20 August 2025 Sentinel-1 scene, exploratory Radiance v2 water detection, UNOSAT reference polygons, mapped OSM infrastructure, candidate flood-aware road routes, hypothetical CP-SAT team assignments, and an evidence-labeled Gemini Commander. The SFINCS solver and finite-crest barrier comparison run on an **artificial grid** in a separate dashboard view. No synthetic floodwater is overlaid on the real Nowshera map.

## Implemented product changes

- Added a seven-scene guided demo with instructions and next/back navigation. Existing view controls remain usable outside demo mode.
- Added clearer map layer controls, opacity, legend and a basemap-outage message. The MapLibre module worker is emitted as a build asset. FastAPI registers `.mjs` as JavaScript on Windows. A CSS specificity fix gives the map a real canvas height; browser tests now require rendered features, not only requested layer counts.
- Deferred the satellite raster and less-used API requests until their view opens. Split MapLibre and the solver chart into separate frontend chunks; the initial JavaScript shell fell from the Module 12 build's 1,625.77 kB to 185.88 kB. The map and worker chunks remain substantial and produce a Vite large-chunk warning.
- Added synthetic playback speed, per-frame maximum, and prominent artificial-grid labels. Frames come from saved SFINCS NetCDF output. Existing route controls clear stale routes when origin, destination or policy changes; saved optimization responses ignore late results from a previous scenario.
- Added one-origin local production hosting via FastAPI while retaining Vite development mode. The Gemini key stays server-side. The launcher checks ports and releases only processes it started.
- Browser tests cover all seven scenes, rendered map features, satellite raster selection, routing policy changes, hypothetical optimization, synthetic playback, mobile navigation, mocked multi-turn Gemini UI, Gemini outage handling, and unavailable online basemap behavior.

## Architecture summary

`frontend/src/App.tsx` controls the seven views and guided demo. `GeographicMap.tsx` renders real EPSG:4326 map layers and displays candidate routes; `SolverChart.tsx` renders the separate artificial SFINCS comparison. The frontend calls allowlisted FastAPI endpoints. FastAPI adapts cached scientific and geographic results; Module 7 routing uses a directed OSM graph, Module 8 assignment uses CP-SAT, and Commander dispatch stays in the validated server tool layer. The production build is served from `frontend/dist` by FastAPI at `/` and `/assets`; API endpoints remain at their established paths.

## Verified evidence

The final production browser run reported zero page errors and unexpected API failures, a visible map with rendered features, and successful demo scenes. `results/module13/browser_validation.json`, `final_validation.json`, `performance_comparison.json`, and `demo_screenshots/` contain the detailed records. Backend tests, Modules 5–12 validators, environment checker, frontend build, and browser tests are part of the final gate. The Gemini integration was previously live-tested across nine read-only tools; routine Module 13 regression uses those verified records and mocked UI calls rather than spending new API quota.

Scientific limitations are listed in [Module 13 known limitations](MODULE13_KNOWN_LIMITATIONS.md). This integration is suitable for presenting a research workflow, not issuing warnings or dispatch orders.
