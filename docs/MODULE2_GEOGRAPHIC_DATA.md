# Module 2 geographic data

Prepared 19 October 2026 for the Module 1 eastern Nowshera focus area. The original [study area](../data/study_area.geojson) remains unchanged. Metric products use **EPSG:32642**; the geographic source mosaic and provisional domain use **EPSG:4326**. These are research inputs, not verified flood forecasts or a ready SFINCS model.

## Elevation

The source is the public **Copernicus DEM GLO-30 2021 COG** collection in the [AWS open-data registry](https://registry.opendata.aws/copernicus-dem/). Four domain-window downloads span tiles N33/E071, N34/E071, N33/E072 and N34/E072. Their source URLs, local filenames, pixel counts and SHA-256 hashes are recorded in [dem_processing.json](../data/processed/module2/dem_processing.json). The [Copernicus Data Space product page](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) identifies GLO-30 as a **digital surface model**; its heights refer to **EGM2008**. The intended 2024_1 native product was not downloaded because [Data Space access](https://documentation.dataspace.copernicus.eu/APIs/OData.html) requires an account/token not available here. Do not label the public 2021 COG as 2024_1.

The source windows were mosaicked in EPSG:4326 and reprojected by bilinear resampling to a 30 m EPSG:32642 grid. Products are [elevation](../data/processed/module2/elevation_epsg32642_30m.tif), [slope in degrees](../data/processed/module2/slope_degrees_epsg32642_30m.tif), and [hillshade](../data/processed/module2/hillshade_epsg32642_30m.tif). The grid is 425 × 309 pixels. All **123,054** pixels whose centers fall inside the provisional domain have valid elevations (100.000% coverage); elevations span **281.50–349.21 m**. Slope and hillshade have 121,593 valid pixels because the slope stencil excludes nearby edges. Review the [elevation map](../results/module2/terrain_elevation_hillshade.png) and [slope and hillshade maps](../results/module2/slope_and_hillshade.png).

The DSM includes surfaces such as buildings and vegetation. Its 30 m cells cannot resolve local drains, narrow embankments, bridge openings or channel bathymetry. No bed or levee correction has been inferred. Elevation plausibility and coverage checks do not prove hydraulic fitness.

## Water network

The current [OpenStreetMap API extract](https://www.openstreetmap.org/copyright) covers the provisional domain, while the Module 1 focus extract supplies infrastructure. The named Kabul River centerline clips to **15.421 km** inside the domain. There are **23** other mapped waterway segments totaling **52.102 km**: 12 canals, 8 other river-tagged segments, 2 streams and 1 pressurised segment. Eight approach the named centerline within 30 m; proximity suggests candidates for manual connection review and does not prove flow connectivity. Two mapped river-water polygons are retained. Mapped water polygons are not surveyed banks, and OSM waterways are not channel cross sections. See the [drainage map](../results/module2/rivers_and_drainage.png).

## Infrastructure in the focus area

Clipped, cleaned layers contain **286 road ways** (83.355 km), **295 road-network intersection points**, **26 buildings**, **17 bridge-tagged road segments**, and **12 critical facilities**: 4 hospitals, 5 schools and 3 police facilities. Road intersections are degree-derived from OSM way topology; they are not a surveyed, routable transport network. Features retain OSM IDs and source tags. The 17 bridges are tagged *segments*, not a count of unique surveyed bridge structures. OSM coverage is incomplete, and the 26 mapped buildings must never be interpreted as the number of real buildings. Current OSM is not an August 2025 snapshot. See the [infrastructure map](../results/module2/roads_and_critical_infrastructure.png).

## Dated flood reference

The [UNOSAT product 4175](https://unosat.org/products/4175) polygon layers were geometry-checked, reprojected and clipped independently to the focus area. The **16 August 2025 HJ-2B** layer has 35 clipped features covering **3.0969 km²** (**12.427%** of focus). The **20 August 2025 Sentinel-2** layer has 143 features covering **2.3267 km²** (**9.336%**). These two acquisitions differ in sensor and date; their areal difference is not a verified flood recession rate. They are preliminary observed flood extents, without flood depth or complete ground truth. See the [dated comparison map](../results/module2/historical_flood_reference.png).

## Reproduce and validate on Windows

From `E:\ALI\floodTwin` in a PowerShell shell with the `floodtwin` Conda environment active:

```powershell
python scripts/module2/download_osm_corridor.py
python scripts/module2/propose_domain.py
python scripts/module2/prepare_dem.py
python scripts/module2/prepare_vectors.py
python scripts/module2/investigate_hydraulics.py
python scripts/module2/generate_maps.py
python scripts/module2/validate.py
```

Downloads are cached. `prepare_dem.py --refresh` repeats the four DEM-window downloads. [vector_processing.json](../data/processed/module2/vector_processing.json), [domain_metadata.json](../data/processed/module2/domain_metadata.json), and the DEM metadata record source and processing details. The raw OSM and raster files are large generated data and ignored by Git; retain or recreate them locally. The validation command checks their presence and hashes.

If Conda is not activated in PowerShell, use `conda run --no-capture-output -n floodtwin python scripts/module2/validate.py` (and the same prefix for each preparation script). Calling the environment's `python.exe` directly can omit `GDAL_DATA` and fail during geospatial processing on Windows.
