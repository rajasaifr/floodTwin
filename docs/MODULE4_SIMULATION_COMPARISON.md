# Module 4 synthetic simulation comparison

The retained example is job `20b9aa1fc6134af881ada2384f3c6885`. Its [run manifest](../results/module4/20b9aa1fc6134af881ada2384f3c6885/manifest.json), [comparison JSON](../results/module4/20b9aa1fc6134af881ada2384f3c6885/comparison/summary.json) and NetCDF files are the numerical record. Generated binaries are ignored by Git. Both SFINCS v2.4.0 runs exited 0, logged `Simulation finished`, had no logged warnings, and produced 7 map and 13 history times. The barrier log reported 10 snapped structure faces.

At a **0.05 m synthetic-depth threshold**, both scenarios flooded **504,000 m²** of the 228 active-cell artificial grid: **zero net extent change**. Using a **0.01 m depth-change tolerance**, 36,000 m² had lower maximum depth and 36,000 m² had higher maximum depth. The largest decrease was **0.03299 m**, the largest increase **0.02353 m**. Depth decreased west of the weir and increased east of it. This is plausible redistribution, **not an overall flood-risk reduction**. Other thresholds, grids, crests and forcing have not been assessed.

SFINCS leaves `hmax` missing in some shallow cells below its wetting threshold while the time-series `h` remains finite. Comparison fills those cells from maximum `h` through time, then compares all **228 active cells**. Identical CRS, x/y grid, mask, bed and timestamps are required; an automated test rejects modified timestamps.

The comparison JSON also records flood area and maximum absolute depth difference at each of the seven map times. In this one-hour experiment, the mapped difference first became nonzero at 00:50 UTC (about 0.002 m) and reached about 0.033 m by 01:00 UTC. No timestep showed a difference in the 0.05 m flooded-area total. The animation shows those actual time slices.

Solver-derived artifacts:

- [Baseline maximum-depth figure](../results/module4/20b9aa1fc6134af881ada2384f3c6885/figures/baseline_max_depth.png)
- [Barrier maximum-depth figure](../results/module4/20b9aa1fc6134af881ada2384f3c6885/figures/barrier_max_depth.png)
- [Maximum-depth difference figure](../results/module4/20b9aa1fc6134af881ada2384f3c6885/figures/maximum_depth_difference.png)
- [Near-weir time comparison](../results/module4/20b9aa1fc6134af881ada2384f3c6885/figures/time_comparison.png)
- [Seven-frame flood animation](../results/module4/20b9aa1fc6134af881ada2384f3c6885/figures/flood_evolution.gif)
- [GeoTIFF comparison directory](../results/module4/20b9aa1fc6134af881ada2384f3c6885/comparison/) with baseline depth, barrier depth and barrier-minus-baseline depth.

The baseline and barrier figures use the same depth scale. GeoTIFF pixels were checked against aligned NetCDF arrays. No damage, population impact, road closure or real protection effectiveness was inferred.

