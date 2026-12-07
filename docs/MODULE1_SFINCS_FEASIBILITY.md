# Module 1 — SFINCS feasibility

**Decision:** The selected eastern Nowshera **dashboard focus area** is a defensible place to continue data preparation. It is **not yet a validated SFINCS computational domain or a calibrated flood model**.

The 24.9212 km² focus box intersects the mapped Kabul River and UNOSAT's August 2025 flood polygons, and includes 83.355 km of mapped OSM highway ways and public facilities. Public Copernicus DEM GLO-30 COG pixels cover it, and Sentinel-1 metadata offers pre/post event observations. HydroMT-SFINCS and the SFINCS executable were verified in Module 0, but no solver configuration or flood run is part of Module 1.

## Terrain

The checked public GLO-30 COG has ~30 m cells; selected-window elevations range from **282.50 to 350.04 m** in the EGM2008 vertical datum. It is a **digital surface model**, with broad floodplain form but insufficient detail for small channels, drains, roads, bridge openings, local levees and embankments. The exact Earth Engine `2024_1` dataset was not read; the preview uses the public 2021-release COG. Module 2 should compare terrain versions, obtain local high-resolution survey or validated corrections where possible, and reconcile vertical datums before constructing topobathymetry. A low DEM pixel in the river corridor is not a surveyed bed elevation.

## River forcing and domain

FFD bulletins provide **observed discharge** at Nowshera at 06:00 PST on six dates. HydroMT-SFINCS supports both **river inflow discharge points** and **water-level boundary forcing** ([official setup guide](https://deltares.github.io/hydromt_sfincs/stable/user_guide/sfincs_model_setup.html)). The available daily flow values do not define an event-scale upstream hydrograph, and **discharge is not water level**. A stage time series, station datum/rating curve or defensible hydraulic conversion, downstream water levels, lateral tributary inputs and rainfall need investigation. Open-Meteo/GloFAS is modeled context, not replacement observed stage.

The 5 km focus box cuts through a meandering river and floodplain. Place **upstream inflow and downstream water-level boundaries outside the protected/town focus**, and leave space for floodplain storage, tributaries and backwater effects. Determine the larger computational domain during Modules 2–3 after reviewing topography and gauge locations; no unverified outer boundary has been drawn here. Test sensitivity to domain extent, roughness, grid resolution, terrain correction and uncertain boundary conditions. Keep the saved 5 km GeoJSON as a dashboard and evaluation focus area.

## Required work before Module 3

1. Locate and document Kabul River gauges and obtain time-resolved 2025 discharge and water-level records with units and datum.
2. Establish upstream/downstream boundary points outside the focus and obtain their time series or a justified reconstruction with uncertainty.
3. Create a corrected topobathymetry raster including channel and embankment evidence; assess 30 m limitations.
4. Build a larger SFINCS mask/grid, choose river and other forcing, and check mass balance and boundary sensitivity.
5. Validate any eventual simulation against dated UNOSAT flood polygons and independent observations. Do not label an unvalidated reconstruction a verified forecast.

See [data availability](MODULE1_DATA_AVAILABILITY.md) for source links and limitations and [study area](MODULE1_STUDY_AREA.md) for the selection evidence.
