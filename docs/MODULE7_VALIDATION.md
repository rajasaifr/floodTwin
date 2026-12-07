# Module 7 validation and readiness

`scripts/module7/validate.py` checks the cached OSM source hash, GraphML node/edge counts, weak-component count, positive metric edge lengths, GeoJSON CRS and counts, real route edge continuity, summed route distances, conservative zero-direct-exposure rule, exported route GeoJSON and five figure files. Module 7 tests cover one-way restrictions, graph connectivity, no path, policy behavior, raster-vector edge exposure, invalid coordinates, endpoint snapping, alternate-route diversity, API input validation and repeatable actual Nowshera route calculations. The full backend suite must be rerun after any routing change.

```powershell
conda run --no-capture-output -n floodtwin python scripts/module7/validate.py
conda run --no-capture-output -n floodtwin python -m pytest backend/tests -q -p no:cacheprovider
```

The read-only API serves `/routing/status` and `/routing/network`; POST `/routing/route`, `/routing/alternatives`, and `/routing/compare` accept only bounded [longitude, latitude] pairs, one of the three policies, optional penalty 0–100, up to three alternatives and `travel_mode=driving`. A route request with no path returns HTTP 409; unsupported travel modes or invalid inputs return 422. The graph is cached in process. The API exposes no arbitrary file or shell access.

**Uncertainties:** Radiance detections on RTC imagery may include permanent water and have no defensible local accuracy estimate. OSM roads are current and incomplete, not event-time observations; geometry may have junction or bridge errors. No traffic, water depth at a carriageway, real closure, bridge inspection, vehicle constraint or turn restrictions are available. Excluding a potentially exposed edge is a conservative *scenario policy*, not a verified passability decision. Routes entering the corridor beyond the SAR footprint have unknown exposure lengths, reported per route.

**Module 8 input:** the route engine and cached route comparisons can supply candidate travel distances, times, reachability and model-exposure flags to a resource optimizer. Module 8 must preserve uncertainty and allow unavailable or unverified travel links; it must not treat these times as emergency response guarantees. No resource allocation was implemented here.
