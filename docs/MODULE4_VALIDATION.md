# Module 4 verification and scientific limits

Run `conda run --no-capture-output -n floodtwin python scripts/module4/validate.py` from the root. It checks manifests, identical shared input hashes, the sole weir configuration change, solver exit/version, NetCDF hashes, snapped structure count, aligned comparison, GeoTIFF pixels, four figures, seven GIF frames, and preservation of the unforced Nowshera template. On 20 October 2026 it reported **0 FAIL**.

The backend suite checks invalid geometry, CRS, crest and missing settings; scenario construction; historical-run rejection; API responses; failed solver handling; alignment rejection; and an actual paired SFINCS integration run. Re-run `conda run --no-capture-output -n floodtwin python -m pytest backend/tests -q -p no:cacheprovider -W error` after changes.

| Check | Result |
|---|---|
| Official finite-crest weir syntax and solver recognition | PASS — 10 snapped faces |
| Baseline and barrier complete with checked outputs | PASS |
| Shared inputs identical except weir setup | PASS |
| Measurable depth redistribution from solver output | PASS |
| Total flooded area changed at 0.05 m | NO — measured zero change; no extent-reduction claim |
| Figures, GeoTIFFs and GIF decode and match outputs | PASS |
| Historical Nowshera protection effect | BLOCKED — no physical baseline or surveyed barrier |
| Full mass-conservation closure | BLOCKED — no complete flux/storage budget |
| Resolution and parameter sensitivity | BLOCKED — one grid, crest and forcing sequence |

Module 4 demonstrates recomputed local water movement in an artificial model. Continuous observed flow, downstream stage with datum, bathymetry/structures, domain review, calibration and uncertainty testing are needed before any real-world barrier assessment. Synthetic results must not be compared to August 2025 UNOSAT observations as historical validation.
