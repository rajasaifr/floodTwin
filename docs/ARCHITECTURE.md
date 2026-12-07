# Architecture and planned interfaces

Module 0 creates directories and development services only. The interfaces below are plans, not implemented APIs. Each artifact should carry scenario ID, source metadata, CRS, timestamps, units, and validation state.

| Module | Inputs | Outputs and planned interface | Depends on |
|---|---|---|---|
| 0 Setup | Tools, environment variables | `/health`, environments, checker | None |
| 1 Study area | UNOSAT extent, OSM context | Verified boundary GeoJSON and CRS | 0 |
| 2 Data prep | Study boundary, DEM, OSM, weather, SAR | Versioned, clipped geographic layers and metadata | 1 |
| 3 Simulation | Terrain, grid, rainfall, river boundary data | SFINCS time series of depth and extent; run manifest | 2 and verified boundary forcing |
| 4 Intervention | Baseline model, barrier geometry | Alternative SFINCS run and difference layers | 3 |
| 5 Satellite | Sentinel-1 SAR, pretrained weights | Observed historical water mask and quality notes | 1, 2 |
| 6 Impact | Flood depths, roads, buildings, facilities | Exposure tables and map layers | 2, 3 |
| 7 Routing | OSM road graph, flood closures, destinations | Candidate route geometry and travel cost | 6 |
| 8 Optimization | Communities, accessibility, teams, constraints | Feasible allocation and unmet demand | 6, 7 |
| 9 Commander | User request and validated tool results | Grounded explanation with provenance | 3, 6, 7, 8 |
| 10 Verification | Simulation, observations, routing and planner outputs | Validation metrics, safety status | 3–9 |
| 11 Digital twin | Versioned layers and scenario results | Interactive React map and comparisons | 3, 6, 9, 10 |
| 12 Evaluation | Historical observations and test scenarios | Simulation and planner evaluations | 3–11 |
| 13 Integration | Verified modules | Hackathon demonstration | 0–12 |

Backend package boundaries match these components. Future API contracts should distinguish queued, running, failed, and verified runs; no synthetic success response should be emitted. SFINCS runs in a separate executable or container; HydroMT-SFINCS has its own Conda environment. The frontend reads `VITE_BACKEND_URL` for future API integration. Map SDK choice is deferred.
