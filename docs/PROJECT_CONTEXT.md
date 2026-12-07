# Project context

FloodTwin is a research prototype for exploring flood consequences and emergency response in Nowshera, Khyber Pakhtunkhwa, Pakistan, near the Kabul River. The first historical case study is the August 2025 flood. The approximately 5 × 5 km study boundary remains unselected and must be verified against observed flood polygons and built infrastructure.

## Problem and users

Disaster management officers need to understand where floodwater may spread, what infrastructure may be affected, and which responses could be useful. Researchers and planners can use FloodTwin to compare scenarios, interventions, routes, and limited rescue resources. A map alone cannot infer flood dynamics: credible scenario analysis requires a physics-based simulation, boundary conditions, and explicit validation against observations.

## Planned architecture

HydroMT-SFINCS prepares geographic input and the Deltares SFINCS executable computes time-varying floodwater. A pretrained Radiance SEN1Floods11 model maps historical water in Sentinel-1 imagery; it does not forecast. GeoPandas, Rasterio, and Shapely assess impacts on OpenStreetMap infrastructure. OSMnx and NetworkX calculate candidate routes. OR-Tools allocates rescue resources. A GPT model through the OpenAI API explains tool results without inventing observations or successful simulations. FastAPI serves the components to a React digital twin, with CesiumJS or MapLibre to be chosen later.

## Limits

This is a hackathon prototype, not an operational flood warning system. Copernicus GLO-30 terrain may miss local drains and embankments. The historical flood extent's coverage of the final study area is unverified. Suitable local Kabul River water-level or discharge observations are still unverified; rainfall alone cannot reconstruct a river flood. All simulated depths and response recommendations need provenance, uncertainty, and validation before interpretation.
