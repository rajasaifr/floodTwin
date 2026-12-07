# Module 1 — Nowshera study area

## Selection

**Selected dashboard focus area: Candidate C, eastern Nowshera town and floodplain.** Its WGS84 bounding box is **west 71.938°, south 34.000°, east 71.992°, north 34.045°**. Area calculated in UTM zone 42N (EPSG:32642) is **24.9212 km²**. The saved boundary is [`data/study_area.geojson`](../data/study_area.geojson); machine-readable provenance and limits are in [`data/study_area_metadata.json`](../data/study_area_metadata.json).

Candidate windows were placed after inspecting the *actual* UNOSAT product 4175 flood polygons in the Nowshera corridor and OSM infrastructure. The eastern window was adjusted west and south to include both town roads and neighboring floodplain. They are research comparison windows, not administrative boundaries or ready-to-run SFINCS domains.

| Metric | A: Western floodplain | B: Central floodplain | C: Eastern town and floodplain |
|---|---:|---:|---:|
| WGS84 bbox (W,S,E,N) | 71.823, 34.008, 71.877, 34.053 | 71.925, 34.008, 71.979, 34.053 | 71.938, 34.000, 71.992, 34.045 |
| Area (km²) | 24.9153 | 24.9184 | 24.9212 |
| OSM highway length (km) | 63.891 | 46.237 | 83.355 |
| Road graph nodes of degree ≥3 | 161 | 115 | 295 |
| Mapped buildings | 0 | 4 | 26 |
| Mapped hospitals / schools | 0 / 1 | 1 / 2 | 4 / 5 |
| Bridge-tagged highway ways | 9 | 11 | 17 |
| UNOSAT 16 Aug flood (km²) | 3.6006 | 5.3070 | 3.0969 |
| UNOSAT 20 Aug flood (km²) | 2.0994 | 3.2758 | 2.3267 |
| 20 Aug flood / window | 8.426% | 13.146% | 9.336% |
| 16 Aug flood intersecting mapped roads (km) | 2.758 | 0.089 | 0.231 |
| 20 Aug flood intersecting mapped roads (km) | 0.220 | 0.001 | 0.033 |
| Distance to mapped river | 0 m (river crosses) | 0 m | 0 m |
| Public GLO-30 preview | 100% valid, 287.00–319.98 m | 100%, 284.00–321.43 m | 100%, 282.50–350.04 m |
| Sentinel-1 GRD scenes, 5–25 Aug | 4 | 4 | 4 |
| Weighted score / 5 | 3.363 | 3.618 | **3.782** |

All numeric geometry metrics derive from [`candidate_metrics.csv`](../data/module1/candidate_metrics.csv). Flood area is clipped UNOSAT **FloodExtent**, not all mapped **WaterExtent**. The two dates are independent satellite snapshots; their areas are not summed into a flood time series. OSM features were downloaded in October 2026, so mapped roads and facilities may have changed since August 2025. OSM building counts are particularly incomplete and are **not** a reliable count of actual buildings. Bridge count is tagged OSM way segments, not surveyed bridge structures. Road intersections are shared OSM highway nodes with at least three neighboring road nodes; they are not verified drivable junctions. An overlay intersection does not establish that a road was impassable or a building was damaged.

## Scoring and confidence

The requested weights are historical flood **30%**, road and infrastructure **25%**, SFINCS feasibility **25%**, satellite and elevation **15%**, and visual potential **5%**. Every component is scored from 0–5, then multiplied by its weight. Exact formulas and each candidate's component scores are in [`scoring_method.json`](../data/module1/scoring_method.json) and the CSV. Historical evidence gives 65% of its component to the larger of the two observed flood areas and 35% to the 20 August area. Infrastructure uses normalized road length, intersections, mapped hospitals/schools and bridge-tagged ways. Sparse building counts are omitted from scoring. SFINCS feasibility is **3/5 for all three**: DEM, river geometry and some observed discharge exist, but water-level and domain conditions do not. Satellite/DEM is **5/5 for all three** based on availability only. Visual potential weights 16 August flooded mapped-road length and mapped facilities.

The **0.164-point C–B lead is modest**. B has the most mapped flood area, but C contains substantially more mapped infrastructure while still overlapping both UNOSAT dates. A has the longest direct 16 August road/flood intersection. Ranking confidence is moderate because OSM mapping is sparse, the DEM is a surface model, and the observed flow record is daily rather than a calibrated boundary hydrograph. The selected area is suitable for the next data-preparation phase, not yet for trustworthy flood-depth estimates.

## Maps

- [Candidate comparison](../results/module1/candidate_comparison.png): all three windows, UNOSAT flood dates, OSM roads and rivers.
- [Flood and infrastructure](../results/module1/flood_infrastructure_map.png): selected C roads, buildings, hospitals, schools, bridge-tagged ways and observed polygons.
- [Elevation](../results/module1/elevation_map.png): public Copernicus GLO-30 COG preview and mapped river.

All maps display source data rather than simulated flooding. Their legends and captions identify preliminary data and mapping limits.
