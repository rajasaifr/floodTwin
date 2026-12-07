# Module 2 hydraulic data inventory

**Conclusion:** Continuous upstream inflow and downstream stage records for a defensible August 2025 Kabul River reconstruction were **not obtained**. The inventory is machine readable in [hydraulic_boundary_inventory.json](../data/processed/module2/hydraulic_boundary_inventory.json). No hydrograph, stage, datum, rating curve or riverbed levels were invented.

## What is observed

The Pakistan Meteorological Department [Flood Forecasting Division (FFD) 2025 bulletin archive](https://ffd.pmd.gov.pk/bulletins/archive?year=2025&page=2) provides six Nowshera, Kabul River discharge entries, each at 06:00 Pakistan Standard Time. The [local CSV](../data/processed/module2/ffd_nowshera_daily_observed_discharge_20250816_20250821.csv) preserves the original units, converted m³/s, PDF URLs and hashes.

| Date in 2025 | Observed bulletin flow (thousand cusecs) | Converted m³/s |
|---|---:|---:|
| 16 August | 109.9 | 3112.02 |
| 17 August | 54.8 | 1551.76 |
| 18 August | 51.1 | 1446.99 |
| 19 August | 59.8 | 1693.35 |
| 20 August | 42.2 | 1194.97 |
| 21 August | 42.2 | 1194.97 |

These are daily snapshots at a named location, not a continuous upstream-boundary hydrograph. The actual flood peak could occur between observations. The bulletins do not establish gauge coordinates, water level, datum or a rating curve.

## Other sources investigated

- The [FFD portal](https://ffd.pmd.gov.pk/) advertises live river monitoring, but no authenticated August 2025 stage/time-series export was obtained. Its [contact page](https://ffd.pmd.gov.pk/contact-us) is the official path for requesting the detailed records.
- The [Federal Flood Commission](https://ffc.gov.pk/) has indexed August 2025 situation-report references to Nowshera and Warsak, but tested direct historic PDF URLs returned HTTP 404; no FFC data were accepted. A [2024 FFC document](https://ffc.gov.pk/wp-content/uploads/2024/06/January_2024_Final.pdf) lists a **proposed** Kabul River at Nowshera hydrological station near 71.98056°E, 34.00694°N. Its operating status and relationship to the FFD observations are unverified. Its coordinates are **not** used as a boundary or gauge location.
- The [Open-Meteo GloFAS API](https://open-meteo.com/en/docs/flood-api) returns **modeled** daily river discharge near the study area. It is not an observed gauge hydrograph or downstream level and has not been adopted as forcing. Rainfall alone is insufficient for this river flood.

## Missing for a credible river-flood run

1. Time-stamped upstream discharge at, or defensibly transferable to, the west boundary, with enough temporal resolution to resolve the event.
2. Downstream water-level time series at, or transferable to, the east boundary, in a stated vertical datum compatible with the DEM.
3. Verified gauge coordinates, observation method, units and timing; stage/discharge rating information if conversion is needed.
4. Riverbed bathymetry, bridge and embankment elevations, and lateral inflows/rainfall as required by the selected model configuration.
5. Independent calibration and evaluation evidence, including observation timing and uncertainty for the UNOSAT reference polygons.

Request hourly or finer August 2025 Kabul discharge **and stage**, station coordinates/datum and rating curves from FFD/PMD and relevant water agencies. Check Warsak and tributary records and travel time before applying them at the proposed west edge. If observations remain unavailable, a reconstructed or modeled forcing may be explored as an explicitly uncertain scenario only after independent comparison with available observations; it cannot be described as an observed hydrograph. The [HydroMT-SFINCS setup guide](https://deltares.github.io/hydromt_sfincs/stable/user_guide/sfincs_model_setup.html) treats discharge inflow and water-level boundaries as distinct inputs.
