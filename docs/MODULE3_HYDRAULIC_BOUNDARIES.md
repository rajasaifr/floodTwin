# Module 3 hydraulic boundary investigation

The [machine-readable source inventory](../data/processed/module3/hydraulic_source_inventory.json) records source URLs, methods, coordinates, time resolution, units, observation status and download state. **No continuous upstream observation or downstream water-level series in a known vertical datum was obtained.** The Module 2 [FFD CSV](../data/processed/module2/ffd_nowshera_daily_observed_discharge_20250816_20250821.csv) has six observed 06:00 PST discharge snapshots, 16–21 August 2025. Their station coordinates and travel-time relationship to the candidate west boundary are unverified.

## Sources reviewed

| Source | Type and coverage | Current use |
|---|---|---|
| [PMD Flood Forecasting Division bulletins](https://ffd.pmd.gov.pk/bulletins/archive?year=2025&page=2) | Observed, one Nowshera discharge figure per day at 06:00 PST, 16–21 August 2025; thousand cusecs converted to m³/s | Context only; not a continuous inflow hydrograph |
| [FFD data-request contact](https://ffd.pmd.gov.pk/contact-us) | Potential detailed discharge, stage, location, datum and rating records | Records not obtained; request needed |
| [WAPDA river-flow portal](https://wapda.gov.pk/river-flow-data/) | Agency river information; no suitable public August 2025 Kabul time series identified | Not used as forcing |
| [Copernicus EWDS GloFAS historical](https://ewds.climate.copernicus.eu/datasets/cems-glofas-historical?tab=overview) | LISFLOOD/ERA5 **modeled daily** discharge on a 0.05° grid; 2025 covered | Dataset reviewed; no authenticated EWDS extraction or stage |
| [Open-Meteo GloFAS API](https://open-meteo.com/en/docs/flood-api) | **Modeled daily** discharge selected from a ~5 km grid; 15–22 August 2025 downloaded | [CSV](../data/processed/module3/glofas_modeled_daily_context.csv) is context only |

The API returned upstream grid center **71.875015°E, 34.025°N** for requested **71.895°E, 34.0418766°N**, and downstream grid center **72.02501°E, 34.025°N** for requested **72.030°E, 34.0246542°N**. The modeled upstream daily series is 804.38–1031.76 m³/s across these eight dates. The 16 August modeled upstream value is **842.34 m³/s**, whereas the FFD Nowshera snapshot is **3112.02 m³/s** at a different, unverified station and time convention. This discrepancy is a warning against treating the selected coarse grid cell as a verified river section; it is **not** a calibrated model-error statistic. Open-Meteo cautions that its nearest 5 km cell may not represent the intended river. [Copernicus GloFAS FAQ](https://confluence.ecmwf.int/spaces/CEMS/pages/315563119/6+FAQ+in+GloFAS) confirms GloFAS predicts discharge, **not water levels**.

## Boundary decision

The map-derived west/east OSM centerline crossings remain location candidates. An observed Nowshera discharge value cannot be moved upstream without station coordinates, flow travel time and tributary accounting. Daily GloFAS discharge cannot resolve the flood peak or supply downstream stage. A stage cannot be calculated from discharge alone without a rating relation or other justified hydraulic model and a compatible vertical datum. The 2021 DSM's EGM2008 heights do not themselves give riverbed or water-surface stage.

An exploratory run with modeled discharge would still need a defensible downstream stage and channel geometry; those are absent. Therefore **Stage B is blocked**, and no GloFAS series was written to `sfincs.dis` for the provisional model. Request time-resolved upstream flow and downstream stage, verified station coordinates and datums, rating information, and bathymetry/structure data from FFD, WAPDA and relevant water agencies. Any future modeled-only forcing must be labeled exploratory and checked against independent records before interpreting flood extent.
