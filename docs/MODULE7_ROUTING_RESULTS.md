# Module 7 routing experiments

All routes use the **same directed OSM graph**. `normal` minimizes road-centreline length. `cautious` adds a default cost of 10 metres per metre intersecting model-detected water plus up to 2 metres per metre within 30 m. `conservative` excludes graph edges with any direct model-water intersection. These are decision policies, **not observed road closures**. Only `driving` is supported. Endpoints must snap to a mapped road node within 250 m; the snap distance is returned and the unmodeled off-network approach is excluded from route length and time.

Estimated times sum centreline length divided by assumed OSM road-class speeds: trunk 50 km/h, primary 40, secondary 35, tertiary 30, residential/unclassified 25, service 15, living street 10, with slower link-road values in `network_metadata.json`. There is no traffic, turn delay, dispatch delay, grade or bridge condition. A longer cautious route may have a much longer time because of its road classes.

| Real mapped pair | Policy | Distance km | Estimated min | Direct model-water km | Reachable |
|---|---|---:|---:|---:|---|
| Qazi Hussain Ahmed Medical Complex → DHQ Hospital | Normal | 3.710833 | 6.070 | 0.304440 | Yes |
| | Cautious | 4.352594 | 14.707 | 0 | Yes |
| | Conservative | 4.352594 | 14.707 | 0 | Yes |
| CMH Nowshera → Nowshera city marker | Normal | 1.930728 | 4.069 | 0.133724 | Yes |
| | Cautious | 1.930728 | 4.069 | 0.133724 | Yes |
| | Conservative | — | — | — | **No path under policy** |
| Mapped “Hospital” → mapped “Police” | Normal | 4.416940 | 7.911 | 0.304440 | Yes |
| | Cautious | 4.728943 | 15.757 | 0 | Yes |
| | Conservative | 4.728943 | 15.757 | 0 | Yes |

The Nowshera city node is a **settlement marker**, not a city boundary or confirmed access point; it snapped 141.326 m to a road node. The other endpoints snap by 3.254–59.287 m. Snapping does not prove a vehicle can reach the mapped facility entrance.

For the Qazi→DHQ pair, the alternative search returned **three distinct** cautious candidates. It repeatedly penalizes already chosen edges and accepts a candidate only when shared directed-edge length divided by the shorter route length is at most **0.80** and the candidate distance is at most 1.8 times the shortest candidate. It may return fewer than three. This is route diversity on mapped geometry, not a guarantee of operational independence.

Full routes, snapped nodes, warnings and exposure lengths are in `data/processed/module7/route_experiments.json`; individual WGS84 LineString GeoJSON features are under `data/processed/module7/routes/`. `results/module7/route_comparison.json` holds the compact policy table and five figures are under `results/module7/figures/`. None is a verified safe route.
