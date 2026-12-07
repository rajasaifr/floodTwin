# Module 3 execution and outputs

## Technical verification: PASS

The official Windows **SFINCS v2.4.0 Galibier Release** solver completed a one-hour **synthetic technical test** with exit code 0. The controlled run recorded in [technical_smoke_verification.json](../results/module3/technical_smoke_verification.json) used a 240-cell artificial flat bed, artificial discharge and water levels, and year-2000 dates. Its solver log confirms that water-level boundaries and discharges were read and that the simulation finished. The output [run directory](../results/module3/runs/) contains `sfincs_map.nc`, `sfincs_his.nc`, logs and an input snapshot per run ID.

The verified run produced **7 map time steps** and **13 point-history time steps**, finite nonnegative depths and the expected 228 active plus 12 water-level-boundary cells. Its maximum artificial depth was about **0.2001 m**. That number measures this test's arbitrary setup and **is not a flood depth at Nowshera**. The solver's NetCDF status was 0; the logged average internal time step was 7.5 s. The latest machine-readable summary reports the actual run ID, runtime, file hash and individual checks.

A complete incoming/outgoing flux and storage-volume budget was not available from this configured test. **Mass-conservation closure is not claimed**; future physical runs need suitable budget diagnostics and independent checks. The SFINCS [output reference](https://sfincs.readthedocs.io/en/latest/output.html) documents available map and history variables.

## Event simulation: BLOCKED

The [provisional 60 m model](../models/sfincs/nowshera_provisional_60m/) is an input template without river inflow or downstream stage. No exploratory or observation-based August 2025 run was executed. Accordingly, **no historical maximum-depth raster, flood extent, water-level raster, impacted roads/buildings summary or hazard map exists**. Producing those from the synthetic smoke test would falsely imply physical relevance.

Milestone status: **technical model setup complete; exploratory simulation blocked; historical reconstruction blocked; historical validation blocked.**
