# Module 7 road network

Module 7 uses the **existing** Module 2 [OpenStreetMap corridor extract](../data/raw/module2/osm_corridor_source.json) from the bounded API request `bbox=71.895,33.99,72.03,34.07`, retrieved 19 October 2026. It does not alter the Module 1 focus boundary or download roads again. The corridor extends beyond the focus to permit candidate detours, but its API bounding box can still truncate longer routes.

The cached `road_segments.geojson` from Module 6 carries exposure classes but does not contain the original junction topology. `backend/routing/graph.py` reconstructs a directed `MultiDiGraph` from raw OSM node references, then checks geospatial conversion using OSMnx. Shared node IDs form junctions; geometric line crossings with distinct OSM nodes remain separate. OSM `oneway=yes`, `oneway=-1`, and roundabouts are directional. Bridge tags and OSM way IDs/tags are retained. Footways, paths, steps, tracks and ways marked private/no motor access are excluded from this **driving** graph. Turn restrictions, turn penalties, lane rules and real bridge condition are not represented.

| Network statistic | Actual value |
|---|---:|
| Nodes | 7,733 |
| Directed edges | 15,882 |
| Unique OSM node-to-node road length | 481.431462 km |
| Weak components | 10 |
| Strong components | 196 |
| Nodes in largest weak component | 7,638 |
| Nodes inside original focus boundary | 1,569 |

The source and flood-mask provenance, road-class speed assumptions and graph diagnostics are in `data/processed/module7/network_metadata.json`. Road nodes and directed edges are saved as metric GeoJSON; the graph is serialized as `road_graph.graphml`. Current OSM is **not** an August 2025 snapshot. A disconnected component or one-way pattern can make a destination unreachable independently of water exposure.

## Exposure transfer

The same Module 5 10 m flood mask and 30 m near threshold as Module 6 are intersected with each graph edge. The graph records direct, near, covered and unknown metres. Edge labels are `potentially_exposed`, `near_detected_water`, `no_detected_exposure`, and `unknown`. Module 6 and Module 7 totals are not identical: Module 6 inventories focus-clipped road ways including some classes excluded from this driving graph; Module 7 includes the larger corridor and directed copies. Three directly exposed OSM way IDs overlap between the Module 6 subset and this graph. Both are geometric model exposures, not confirmed closures.

To rebuild from cached inputs:

```powershell
conda run --no-capture-output -n floodtwin python scripts/module7/build_network.py
```
