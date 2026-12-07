# Module 6 exploratory impact analysis

Module 6 overlays the **actual Module 5 pretrained-model water mask** from the 20 August 2025 Sentinel-1 RTC scene on the unchanged Nowshera focus area. It does not use synthetic SFINCS depths or assert observed damage. All output geometry uses EPSG:32642. The source inventory is the Module 2 OSM extract (retrieved 19 October 2026), so mapped objects are not an August 2025 inventory.

## Method and thresholds

`backend/impact/service.py` converts valid 10 m mask pixels and predicted wet pixels into metric polygons. It clips Module 2 road ways, building footprints, facility geometries and bridge-tagged ways to the focus area. It rejects duplicate OSM IDs, invalid geometry and missing CRS. OSM IDs and tags are retained in the output. Road centreline geometry is partitioned into direct intersection, within **30 m** of detected water, outside detected water, and outside observation. For roads that lie on a pixel boundary, a 1 mm geometric tolerance prevents double counting. A building/facility is classified by direct geometric intersection, then 30 m proximity; partial/no observation is flagged separately. Near is geometric proximity, not inundation.

The full `road_segments.geojson` contains segment IDs, original OSM way IDs and classifications for possible Module 7 graph preparation. `exposed_roads.geojson` holds direct/near subsets. `exposed_buildings.geojson`, `exposed_facilities.geojson`, and `infrastructure_inventory.geojson` contain the other mapped features. `impact_summary.json` records counts, lengths, thresholds, source paths and limitations. The available OSM extract has one Nowshera city **marker**, not a settlement polygon; no settlement area or population is calculated.

## Actual outputs

At the 0.25 Module 5 model-score threshold, 2.0851 km² of valid focus pixels are model-detected water. The inventory contains 286 mapped road ways (326 classified segments), 26 building footprints, 12 mapped facilities (4 hospitals, 5 schools, 3 police), 17 bridge-tagged ways and one settlement marker.

| Road centreline class | Length (km) |
|---|---:|
| Intersecting detected water | 0.475133 |
| Within 30 m, excluding direct segments | 0.626095 |
| Outside detected water in observed footprint | 82.111956 |
| Outside SAR observation footprint | 0.141860 |

One mapped building intersects the model mask, but the intersected footprint area is only **0.234 m²**, a pixel-edge sliver. Another is within 30 m; 20 are outside detected water and four are only partially observed. No mapped facility intersects or is within 30 m of the mask. Model-detected water can include permanent river water; these counts reflect sparse OSM mapping and model uncertainty and are not proof of event flooding or of no affected buildings or facilities.

`results/module6/infrastructure_flood_map.png` shows road classes and facilities against detected water. `results/module6/exposure_summary.png` shows road-centreline lengths. API routes `/impact/status`, `/impact/summary`, `/impact/roads`, and `/impact/facilities` serve allowlisted cached results. There is no arbitrary path or execution API.

The reusable `depth_exposure` function accepts a georeferenced metre-depth raster and classifies a feature against a configurable depth threshold. No synthetic SFINCS raster was applied to Nowshera impact totals. Future use must attach a calibrated/model-run provenance classification before interpretation.

## Reproduce from cached inputs

```powershell
conda run --no-capture-output -n floodtwin python scripts/module6/run_analysis.py
conda run --no-capture-output -n floodtwin python scripts/module6/generate_maps.py
conda run --no-capture-output -n floodtwin python scripts/module6/validate.py
conda run --no-capture-output -n floodtwin python -m pytest backend/tests/test_impact.py -q -p no:cacheprovider
```

The first command is deterministic for unchanged inputs. It does not download data or rerun Radiance. `data/processed/module6/impact_summary.json` is the authoritative machine-readable count table.
