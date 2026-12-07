# FloodTwin

FloodTwin is a research prototype for flood simulation and response planning in Nowshera, Pakistan. Module 0 provides the development environments, a FastAPI health endpoint, and a minimal React application. Module 1 selects a source-backed Nowshera focus area using historical flood polygons and geographic data. Module 2 prepares geographic inputs and inventories hydraulic-data gaps. Module 3 builds an unforced provisional SFINCS grid and verifies the solver with a separate synthetic technical test. Module 4 runs a paired artificial baseline and temporary-weir experiment. No August 2025 flood simulation has run.

See [setup](docs/SETUP.md), [architecture](docs/ARCHITECTURE.md), and [roadmap](docs/ROADMAP.md). Simulated outputs must never be presented as verified forecasts.

## Module 0 status (Windows, 2026-10-19)

Miniforge/Conda 26.7.2, the Python 3.11.17 `floodtwin` environment, and the separate HydroMT 0.10.1 / HydroMT-SFINCS 1.2.2 environment are installed. The official Windows SFINCS v2.4.0 executable starts and reports its version. The backend health test, React production build, and environment checker pass. See [SETUP.md](docs/SETUP.md) for commands and the limits of the Module 0 startup check.

## Module 1 study area

The selected eastern Nowshera dashboard focus window is **71.938–71.992°E, 34.000–34.045°N (24.9212 km²)**. It overlaps UNOSAT's 16 and 20 August 2025 preliminary flood polygons and contains mapped roads, buildings and public facilities. The focus window is not yet a SFINCS computational domain. See [study-area comparison](docs/MODULE1_STUDY_AREA.md), [data availability](docs/MODULE1_DATA_AVAILABILITY.md), and [SFINCS feasibility](docs/MODULE1_SFINCS_FEASIBILITY.md).

To reproduce the selection in the active `floodtwin` environment, run the commands in [Module 1 data availability](docs/MODULE1_DATA_AVAILABILITY.md#reproduce-on-windows). Small Module 1 summaries and maps can be versioned; raw OSM, UNOSAT ZIP/PDF and DEM downloads remain ignored by Git.

## Module 2 geographic preparation

The 2021 public Copernicus GLO-30 **DSM** covers 100% of a separate provisional 110.7507 km² computational domain. Module 2 also prepares 30 m EPSG:32642 elevation, slope and hillshade; mapped Kabul River and drainage; focus-area roads, buildings and facilities; and two dated UNOSAT flood reference layers. Six maps and machine-readable provenance are in `results/module2/` and `data/processed/module2/`. See [geographic data](docs/MODULE2_GEOGRAPHIC_DATA.md), [hydraulic inventory](docs/MODULE2_HYDRAULIC_DATA.md) and [domain feasibility](docs/MODULE2_DOMAIN_FEASIBILITY.md).

In the active `floodtwin` environment, run `python scripts/module2/validate.py` to check Module 2. The full cached reproduction commands are in the geographic-data report. Module 3 requires defensible continuous upstream discharge, downstream stage/datum and terrain/channel corrections; six daily FFD discharge snapshots do not provide these inputs.

## Module 3 SFINCS setup

The 60 m provisional EPSG:32642 grid has 33,015 cells, with 31,132 active. It uses the Module 2 digital surface model and uniform, uncalibrated Manning roughness. It has **no historical river forcing**. A separate artificial 240-cell SFINCS model completed a one-hour technical run with checked NetCDF output. These artificial depths are not Nowshera flood estimates. See [setup](docs/MODULE3_SFINCS_SETUP.md), [hydraulic boundaries](docs/MODULE3_HYDRAULIC_BOUNDARIES.md), [execution results](docs/MODULE3_SIMULATION_RESULTS.md), and [validation](docs/MODULE3_VALIDATION.md).

Run `conda run --no-capture-output -n floodtwin python scripts/module3/run_smoke.py` for a new synthetic test and `conda run --no-capture-output -n hydromt-sfincs python scripts/module3/validate.py` for the full Module 3 check. The API exposes an allowlisted synthetic runner under `/simulations`; the historical model is blocked from execution. A meaningful August 2025 run still requires continuous inflow, downstream stage with datum and corrected channel/structure terrain.

## Module 4 synthetic barrier experiment

SFINCS v2.4.0 completed matched one-hour baseline and finite-crest weir runs on the artificial 20 × 12 grid. The solver logged 10 snapped structure faces. Maximum depth decreased on one side and increased on the other; total flooded area at the 0.05 m test threshold remained the same. These changes are **synthetic flow redistribution**, not Nowshera flood protection. See [intervention setup](docs/MODULE4_INTERVENTIONS.md), [comparison and figures](docs/MODULE4_SIMULATION_COMPARISON.md), and [validation](docs/MODULE4_VALIDATION.md).

Run `conda run --no-capture-output -n floodtwin python scripts/module4/run_experiment.py` to create a new paired run and figures, then `conda run --no-capture-output -n floodtwin python scripts/module4/validate.py` to verify it. Local `/interventions` API endpoints accept only the allowlisted synthetic model; the Nowshera template remains blocked.

## Modules 5–6: satellite detection and exploratory exposure

Corrected pretrained Radiance v2 ran on real 20 August 2025 Sentinel-1 RTC imagery. It generated 10 m georeferenced model scores, a 0.25-threshold mask, polygons and five maps. Its 777,800 m² overlap with UNOSAT is descriptive; local IoU/precision/recall/F1 are blocked by missing confirmed dry reference coverage, timing differences and the RTC input-domain shift. See [satellite data](docs/MODULE5_SATELLITE_DATA.md), [model](docs/MODULE5_MODEL_AND_PREPROCESSING.md), [evaluation](docs/MODULE5_EVALUATION.md) and [results](docs/MODULE5_RESULTS.md).

Module 6 overlays that exploratory mask on the current OSM inventory: 0.475133 km of road centrelines directly intersect detected water and 0.626095 km are within 30 m. One of 26 mapped building footprints has a tiny 0.234 m² intersection; no mapped hospital, school or police facility intersects. These are geometric model-exposure findings, not observed damage or route safety. See [impact analysis](docs/MODULE6_IMPACT_ANALYSIS.md) and [validation](docs/MODULE6_VALIDATION.md).

In the `floodtwin` environment, run `python scripts/module5/validate.py`, `python scripts/module6/run_analysis.py`, `python scripts/module6/generate_maps.py`, and `python scripts/module6/validate.py`. API routes are under `/satellite` and `/impact`. Module 7 uses the exposure inventory as an input to a separately constructed directed road graph.

## Module 7 candidate emergency routing

Module 7 reconstructs a directed driving graph from the existing Nowshera OSM corridor extract: 7,733 nodes, 15,882 directed edges and 481.431462 km of unique node-to-node road length across the larger corridor. It overlays the Module 5 satellite-model mask with the 30 m near threshold and compares normal, cautious-penalty and conservative-exclusion policies on that graph. Actual mapped-location experiments include a Qazi Medical Complex to DHQ Hospital candidate that changes from 3.710833 km (0.304440 km intersecting model water) to 4.352594 km (zero model-water intersection). A separate CMH-to-city-marker conservative policy has no path. These are **candidate policy routes, not verified safe roads or confirmed closures**. See [road network](docs/MODULE7_ROAD_NETWORK.md), [routing results](docs/MODULE7_ROUTING_RESULTS.md) and [validation](docs/MODULE7_VALIDATION.md).

Build with `conda run --no-capture-output -n floodtwin python scripts/module7/build_network.py`, run `scripts/module7/run_experiments.py` and `scripts/module7/generate_maps.py`, then verify with `scripts/module7/validate.py`. The `/routing` API serves status, network metadata, route, alternatives and comparison.

## Module 8 hypothetical rescue assignment

Module 8 uses OR-Tools CP-SAT and the cached Module 7 road graph to assign limited **hypothetical** teams to real mapped Nowshera locations. The objective first maximizes priority-weighted abstract demand served, then minimizes estimated travel seconds. Three saved scenarios compare normal, cautious and conservative route policies with an urgency-first greedy baseline. CP-SAT proved all three saved assignments optimal under their stated constraints: weighted service **22, 22 and 8**; unmet abstract demand **2, 2 and 5** units. These are planning tokens, not people or confirmed incidents. See [model](docs/MODULE8_OPTIMIZATION_MODEL.md), [scenario results](docs/MODULE8_SCENARIOS_AND_RESULTS.md) and [validation](docs/MODULE8_VALIDATION.md).

Run `scripts/module8/build_scenarios.py`, `scripts/module8/run_experiments.py`, `scripts/module8/generate_maps.py` and `scripts/module8/validate.py` in the `floodtwin` environment. `/optimization` endpoints provide allowlisted scenarios, bounded solving, stored results and greedy comparison.

## Modules 9-10 AI Commander and verification

The Commander selects nine read-only, allowlisted tools for satellite observations, impact, synthetic SFINCS, routing and hypothetical optimization. Module 10 adds the official Gemini SDK with manual function calling; OpenAI remains an optional provider. Set `LLM_PROVIDER=gemini`, `GEMINI_MODEL=gemini-3.5-flash-lite`, and your key in the ignored `.env`. The Commander checks tool arguments and evidence, bounds tool calls, and replaces unsupported numerical prose with deterministic summaries. The API contract remains `/commander/status`, `/commander/tools`, and `/commander/chat`. See [Gemini integration](docs/MODULE10_GEMINI_INTEGRATION.md), [verification](docs/MODULE10_VERIFICATION.md), [adversarial testing](docs/MODULE10_ADVERSARIAL_TESTING.md), and [results](docs/MODULE10_RESULTS.md).

Run `python scripts/module10/smoke_test_gemini.py` for the small live check and `python scripts/module10/validate.py` for offline verification in the `floodtwin` environment. No Commander answer is an operational flood warning or dispatch instruction.



## Module 11 interactive digital twin

A MapLibre-based Nowshera dashboard now connects real Sentinel-1 VV imagery, Radiance model water and score layers, UNOSAT polygons, mapped infrastructure, candidate road routes, and hypothetical rescue assignments. Synthetic SFINCS smoke and barrier runs play on a separate artificial grid with a visible non-forecast label. Gemini chat shows validated tool evidence and warnings. See the [architecture](docs/MODULE11_DASHBOARD_ARCHITECTURE.md), [user guide](docs/MODULE11_USER_GUIDE.md), [integration tests](docs/MODULE11_INTEGRATION_TESTS.md), and [known limitations](docs/MODULE11_KNOWN_LIMITATIONS.md).

Start the FastAPI backend with `python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000` inside the `floodtwin` environment, then run `npm.cmd run dev` from `frontend` and open `http://127.0.0.1:5173/`. The exact Windows commands are in the user guide. A connected OSM basemap is useful for the demo; local overlays are served from saved project artifacts. Historical hydraulic reconstruction and local satellite accuracy scoring remain blocked by documented source gaps.

## Module 12 end-to-end evaluation

Module 12 measured the synthetic SFINCS solver, cached Sentinel-1 model scores, exploratory infrastructure intersections, candidate routes, hypothetical OR-Tools plans, recorded Gemini tool checks, and browser interactions. Four integration workflows passed while historical hydraulic reconstruction, local satellite accuracy metrics, mass-balance closure and operational safety remain blocked or unverified. The [evaluation methods](docs/MODULE12_EVALUATION_METHODS.md), [measured results](docs/MODULE12_RESULTS.md), and [limitations](docs/MODULE12_LIMITATIONS.md) link to machine-readable records in `results/module12/`. Run `conda run --no-capture-output -n floodtwin python scripts/module12/validate.py` from the project root. Module 13 later fixed a blank map canvas that Module 12's layer-request timing did not detect; the old timing is not a rendered-map benchmark.

## Module 13 local hackathon demonstration

The final dashboard has a seven-scene guided demo, responsive map controls, actual rendered MapLibre layers, a separate synthetic SFINCS playback, candidate route and hypothetical assignment comparisons, and evidence-labeled Gemini chat. The Windows launcher builds and serves the production frontend and API on one local origin:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start_floodtwin.ps1 -Mode Production
```

Open `http://127.0.0.1:8000/`, then choose **Start Guided Demo**. The launcher checks dependencies and ports and stops only its own processes when you press Enter. For hot-reload development use `-Mode Development` and open `http://127.0.0.1:5173/`. See [final integration](docs/MODULE13_FINAL_INTEGRATION.md), [deployment](docs/MODULE13_DEPLOYMENT.md), [demo guide](docs/MODULE13_DEMO_GUIDE.md), and [known limitations](docs/MODULE13_KNOWN_LIMITATIONS.md). This is a research demonstration, not a flood warning or emergency dispatch system. No public deployment has been performed.
