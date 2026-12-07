# Module 4: synthetic temporary barrier

**Verified 20 October 2026.** This is an artificial hydrodynamic experiment, not a reconstruction or flood-protection assessment for Nowshera.

## SFINCS method

The installed **SFINCS v2.4.0 Galibier Release** accepts a finite-crest **weir**. The [official structures manual](https://sfincs.readthedocs.io/en/latest/input_structures.html) specifies `weirfile = sfincs.weir`, a named polyline, `2 4` for two points with four values each, and each point's projected x, y, crest elevation and discharge coefficient. It says the polyline snaps to grid faces and water can pass over its crest. A thin dam would be infinitely high. [HydroMT-SFINCS supports weir setup](https://deltares.github.io/hydromt_sfincs/v1.0.2/user_guide/sfincs_model_setup.html); this experiment writes the documented native ASCII format directly and checks the installed solver log for snapped faces.

The baseline and barrier copies share identical hashes for terrain, mask, index, roughness, level boundary, discharge forcing and observation point. `sfincs.inp` gains only `weirfile = sfincs.weir` in the barrier copy; only that copy has `sfincs.weir`. Each [scenario pair](../scenarios/module4/) records configuration hashes. Neither run alters the Module 3 source model.

## Artificial setup

- Grid: 20 × 12 cells at 60 m, EPSG:32642, flat artificial bed 0 m in an **arbitrary local vertical datum**; 228 active and 12 eastern level-boundary cells.
- Existing synthetic forcing: eastern level 0.1, 0.2, 0.1 m and western point discharge 2, 4, 2 m³/s at 00:00, 00:30 and 01:00 UTC on **1 January 2000**. One-hour run; 7 map and 13 history samples.
- Weir: line from (775600, 3767060) to (775600, 3767660) m; 600 m long; crest **0.35 m in the arbitrary datum**; discharge coefficient **0.6**. It crosses the east-west water path, leaving north and south gaps. These values are illustrative, not measurements.
- SFINCS logged **10 structure u/v faces** after snapping. No real road, embankment or river geometry is implied by these coordinates.

## Reproduce and use the API

From `E:\ALI\floodTwin` in PowerShell:

```powershell
$conda = "$env:USERPROFILE\Miniforge3\Scripts\conda.exe"
& $conda run --no-capture-output -n floodtwin python scripts/module4/run_experiment.py
& $conda run --no-capture-output -n floodtwin python scripts/module4/validate.py
& $conda run --no-capture-output -n floodtwin python -m pytest backend/tests -q -p no:cacheprovider -W error
```

The first command creates unique `scenarios/module4/<job-id>/` inputs and `results/module4/<job-id>/` solver runs, maps, figures, animation, manifest and comparison JSON. `results/module4/latest_job.json` identifies the last scripted experiment. Generated NetCDF, rasters and figures stay out of Git.

Start the local API with `conda run --no-capture-output -n floodtwin python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000`. Endpoints: `GET /interventions/types`, `POST /interventions/validate`, `POST /interventions/scenarios`, `GET /interventions/scenarios/{job_id}`, and `GET /interventions/scenarios/{job_id}/comparison`. The POST runs the short pair synchronously and returns HTTP 201 after checked completion. The API accepts no executable or model file path and rejects the unforced Nowshera model with HTTP 409. This unauthenticated localhost interface must not be exposed publicly.

Example request body:

```json
{"model_id":"technical_smoke_synthetic","intervention_type":"temporary_barrier","scenario_id":"synthetic_barrier","crs":"EPSG:32642","vertical_datum":"synthetic_arbitrary_local_0m","geometry":[[775600,3767060],[775600,3767660]],"crest_elevation_m":0.35,"discharge_coefficient":0.6}
```

Validation checks CRS, line geometry, placement, finite crest, coefficient and the synthetic vertical reference. It does not validate a real-world design height or structural stability.
