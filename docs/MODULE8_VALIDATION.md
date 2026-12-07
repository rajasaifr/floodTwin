# Module 8 validation and limitations

`scripts/module8/validate.py` checks OSM source hashes, EPSG:32642 mapped locations, strict scenario JSON, same teams and demand across normal/cautious runs, route-matrix completeness, valid real route geometries, exact solver statuses, assignment feasibility, recomputed service/unmet totals, conservative zero-direct-exposure assignments, CSV rows and five readable maps. The saved CP-SAT assignments have independently passed team uniqueness, availability, capacity, capability, route feasibility, response-time and destination-demand checks. No validation proves real-world rescue outcomes.

`backend/tests/test_optimization.py` tests invalid inputs, missing routes, time limits, priority and capacity, an intentionally infeasible full-demand case, solver status, greedy feasibility, deterministic assignments, actual Nowshera graph integration, route caching, conservative policy behavior and allowlisted API responses. Run the full backend suite to catch regressions in Modules 0–7:

```powershell
conda run --no-capture-output -n floodtwin python scripts/module8/validate.py
conda run --no-capture-output -n floodtwin python -m pytest backend/tests -q -p no:cacheprovider
```

Verification on 22 October 2026: Module 8 validator **PASS** (3 scenarios, 8 assignments, 5 figures, all saved statuses `OPTIMAL`); Module 8 tests **7 passed**; full backend suite **29 passed, 3 upstream Rasterio deprecation warnings**. Module 5, 6, and 7 validators all **PASS**. The Module 0 environment checker reported **0 failed checks**. Native PyTorch/OR-Tools DLL loading failed in the combined suite before the isolated CP-SAT worker was added; the full suite passed afterward. The CSV records capability-matched route-unreachable counts separately from road-network-unreachable counts, and records solver-stage runtime for CP-SAT rows.

The `/optimization` API accepts only three locally defined scenarios, bounded solver time, and the cached Module 7 graph. It exposes no arbitrary coordinates, filesystem paths, remote downloads or shell commands. HTTP 422 rejects unsupported inputs; unknown stored result IDs return 404. The solver and route engine retain explicit warnings for later explanation by Module 9.

**Limits:** The teams and demand are fictional. OSM roads are current and can omit connections or turns. Facilities are mapped points/polygons, not confirmed staging areas or entrances. Route speeds ignore traffic, loading, dispatch and road condition. Radiance's RTC-based model mask has no defensible local accuracy score; neither its detections nor conservative exclusions establish closures. Unserved demand is a property of this bounded hypothetical scenario, not evidence of unmet real emergency need.

**Module 9 handoff:** The validated allowlisted API can provide scenario assumptions, route matrices, solver status, assignments, unmet units, baseline comparisons and uncertainty text to an AI Commander. Its explanations must keep hypothetical demand and unverified road exposure explicit. Module 9 is not implemented here.
