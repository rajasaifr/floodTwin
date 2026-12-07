# Module 11 known limitations and open data checks

## Hydraulic reconstruction

The cached FFD archive provides six daily Nowshera discharge snapshots from 16-21 August 2025, not a continuous upstream boundary series. The station coordinates and travel time to the model boundary remain unverified. No downstream stage series with a documented vertical datum, rating relationship, surveyed bathymetry, or embankment elevations has been obtained. [FFD](https://ffd.pmd.gov.pk/) publishes current/archived flood information; the project has not obtained the detailed historical gauge records. [Copernicus GloFAS historical](https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical?tab=overview) is modeled daily discharge at a coarse 0.05-degree grid, not measured stage. [SFINCS documentation](https://sfincs.readthedocs.io/en/stable/overview.html) describes upstream discharge and downstream water-level forcing for riverine models. A discharge-to-stage conversion is not justified here. Historical August 2025 SFINCS reconstruction remains **BLOCKED**. The optional terrain-informed exploratory run was not attempted because its downstream stage and channel assumptions would remain unconstrained.

## Satellite accuracy

The actual UNOSAT shapefile package contains `HJ2B_20250816_AnalysisExtent_PK.shp` for 16 August but no corresponding 20 August analysis-coverage GIS layer. The [20 August product](https://unosat.org/products/4175) depicts an analysis extent on its map, but the downloaded GIS package does not establish a precise confirmed-dry evaluation mask for that date. Sentinel-1 RTC and UNOSAT Sentinel-2 imagery were acquired about 4 h 38 min apart; the Radiance model has an RTC input-domain shift. The 777,800 m2 intersection is descriptive. IoU, precision, recall, and F1 remain **BLOCKED**. The 16 August extent cannot be used as 20 August confirmed-dry coverage.

## Product limitations

The map is 2D MapLibre, with no Cesium 3D terrain. External OSM basemap tiles require connectivity. OSM inventory is incomplete and not an August 2025 snapshot. Roads that intersect AI-detected water are not confirmed closed, and candidate routes are not guaranteed safe. Rescue teams, urgency and demand are hypothetical. Gemini answers are bounded by available tools but not perfectly fact-checked. All synthetic SFINCS outputs use an artificial domain and must never be shown as Nowshera flood forecasts.
