# Module 3 SFINCS technical setup

**Verified on 20 October 2026:** a reproducible geographic SFINCS input template and a completed synthetic technical smoke test exist. No August 2025 river-flood simulation was run. The original [focus area](../data/study_area.geojson) and Module 2 outputs were preserved.

## Installed tools and supported formats

The installed versions are **HydroMT 0.10.1**, **HydroMT-SFINCS 1.2.2**, and the official Windows **SFINCS v2.4.0 Galibier Release** executable. HydroMT's [model setup guide](https://deltares.github.io/hydromt_sfincs/stable/user_guide/sfincs_model_setup.html) documents grid, elevation, mask and roughness methods. The [SFINCS v2.4 input manual](https://sfincs.readthedocs.io/en/latest/input.html) documents `sfincs.inp`, binary grids and point forcing; the actual solver accepted the generated files.

The installed HydroMT-SFINCS forcing helper calls `pandas.Index.is_integer()`, which is absent from the installed Pandas. Its read-forcing path also passes the removed `delim_whitespace` argument. The workflow uses HydroMT for grid, elevation, mask and Manning input and writes the smoke test's small `bnd/bzs` and `src/dis` files in the [official SFINCS ASCII format](https://sfincs.readthedocs.io/en/latest/input_forcing.html). The validation script reads HydroMT grid/config only and validates forcing files directly. No scientific package was downgraded.

## Provisional Nowshera model template

[Model directory](../models/sfincs/nowshera_provisional_60m/) is an **unforced input template**. Its source is the separate Module 2 provisional domain: 71.895–72.030°E, 33.990–34.070°N (110.7507 km²), transformed to EPSG:32642. The 60 m regular grid has **213 × 155 = 33,015 cells**, of which **31,132 are active** and **1,883 inactive**. A 30 m grid would have **425 × 309 = 131,325 cells**. The 60 m option keeps the initial computational cost practical while retaining the 30 m DSM as a resampled elevation source. Neither resolution resolves narrow channels or structures.

`sfincs.dep` uses the Module 2 **Copernicus GLO-30 2021 digital surface model**, with source heights referenced to **EGM2008**. It is not corrected topobathymetry. `sfincs.man` uses a uniform **Manning n = 0.04 s/m^(1/3)** solely as an uncalibrated setup assumption. The model mask has no boundary cells; mapped river entry/exit points are candidates only. No road, bridge, levee, riverbed or drain hydraulic structure was inserted. River flow is therefore **not represented adequately for a historical run**.

The template's target timestamps are 16 August 2025 00:00 UTC through 22 August 2025 00:00 UTC. Its `dtout=3600 s`, `dtmaxout=86400 s`, maximum numerical step `dtmax=30 s`, zero spin-up, zero initial level and simplified no-advection setting are **configuration placeholders**. The template has no discharge or stage forcing files, so running it would produce no meaningful historical result. Its [metadata](../data/processed/module3/provisional_model_metadata.json) marks it blocked.

## Technical smoke model

[Synthetic model directory](../models/sfincs/technical_smoke_synthetic/) has a **20 × 12 cell, 60 m** grid in EPSG:32642; 228 cells are active and 12 eastern cells have a water-level boundary. Its bed is an artificial flat **0 m in an arbitrary datum**. Artificial water levels of 0.1, 0.2, 0.1 m and discharges of 2, 4, 2 m³/s occur at 00:00, 00:30 and 01:00 UTC on **1 January 2000**. Uniform Manning n is 0.04. This model checks input parsing, water movement, output and numerical completion only. Its values cannot be interpreted as Nowshera depths.

## Reproduce on Windows PowerShell

From `E:\ALI\floodTwin`:

```powershell
$conda = "$env:USERPROFILE\Miniforge3\Scripts\conda.exe"
& $conda run --no-capture-output -n floodtwin python scripts/module3/investigate_boundaries.py
& $conda run --no-capture-output -n hydromt-sfincs python scripts/module3/build_models.py
& $conda run --no-capture-output -n floodtwin python scripts/module3/run_smoke.py
& $conda run --no-capture-output -n hydromt-sfincs python scripts/module3/validate.py
& $conda run --no-capture-output -n floodtwin python -m pytest backend/tests -q -p no:cacheprovider
```

`run_smoke.py` locates the verified solver under `docker/solver/` or uses `SFINCS_EXECUTABLE`. It copies only allowlisted inputs into an isolated `results/module3/runs/<run-id>/` directory and executes SFINCS there. The executable loads its DLLs beside `sfincs.exe`; model files and outputs are read/written in the run directory. Raw downloads, solver binaries, binary grids and NetCDF outputs remain outside Git. For a manual smoke start, change into `models/sfincs/technical_smoke_synthetic` and invoke the verified `sfincs.exe` path in [SETUP.md](SETUP.md); the scripted route records and checks the run automatically.

## Local backend interface

Start the local API with `conda run --no-capture-output -n floodtwin python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000` from the repository root. The following endpoints were verified over HTTP on localhost (port 8001 during verification):

| Endpoint | Behavior |
|---|---|
| `GET /health` | Existing Module 0 health response |
| `GET /simulations/models` and `GET /simulations/models/{model_id}` | Allowlisted model IDs, classification, runnable status and metadata |
| `POST /simulations/models/technical_smoke_synthetic/runs` | Starts only the synthetic test in a fresh run directory; returns HTTP 202 and a run ID |
| `POST /simulations/models/nowshera_provisional_60m/runs` | Returns HTTP 409: required hydraulic forcing is missing |
| `GET /simulations/runs/{run_id}` | Reports run state and completion |
| `GET /simulations/runs/{run_id}/result` | Returns checked NetCDF metadata with a synthetic-only warning |

Unknown model or run IDs return HTTP 404. The process uses an allowlisted executable and fixed input filenames with `shell=False`; no arbitrary command or model path is accepted. This is a **localhost development interface** without user authentication and must not be exposed as a public service in this form. If the API restarts during a run, a later status read can recover a completed run from the solver log and NetCDF file; an incomplete run without its process handle is reported as unknown.

## What must change before a physical run

Obtain boundary hydrographs and stage/datum, survey or defensibly reconstruct channel and structure elevations, review floodplain exits and river width, classify spatial roughness and lateral inflows, then evaluate 30/60 m and boundary sensitivity. The present provisional rectangle is a screening extent: only about **1.22 km** of south margin separates it from the focus, and possible spill beyond that edge is untested. No spin-up interval is justified until forcing and initial state records are available.
