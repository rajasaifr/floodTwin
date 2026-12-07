# Module 3 validation and scientific gate

Run `conda run --no-capture-output -n hydromt-sfincs python scripts/module3/validate.py` from the repository root. It checks source CRS and 30 m resolution, domain containment, candidate river crossings, 30/60 m cell counts, binary SFINCS files, mask cells, finite elevation, Manning input, synthetic forcing timestamps and values, solver log, NetCDF map/history integrity and numeric bounds. It also checks that the provisional August 2025 template has **no invented forcing or simulated output**.

The current validation reports **0 FAIL**. It marks the following as **BLOCKED**:

- A 16–21 August historical or exploratory river-flood simulation: continuous inflow, downstream stage/datum and channel geometry are missing.
- UNOSAT comparison: the only executed run has artificial bed and forcing dated 2000, so comparing it with 16/20 August 2025 observations would be meaningless.
- Conservation closure: the technical run did not produce a complete flux/volume budget. Completion and finite depths are not a mass-balance test.

When a defensible dated simulation exists, compare its 16 and 20 August **time-matched** water-depth grids against the corresponding UNOSAT layers, reprojected to the identical EPSG:32642 grid and focus mask. Predeclare a physically meaningful depth threshold and calculate intersection-over-union, precision, recall, F1 and flooded-area difference from the same valid pixels. Account for observation time windows, sensor limits, false wet/dry classification, dry pixels, and uncertain terrain and forcing. No such metrics were calculated in Module 3.

