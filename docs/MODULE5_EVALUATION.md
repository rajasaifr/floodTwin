# Module 5 evaluation

The actual 20 August 2025 SAR result contains 20,851 detected 10 m pixels (2.0851 km²). Rasterized UNOSAT preliminary flood polygons contain 23,261 pixels (2.3261 km²). Their same-day spatial overlap is 7,778 pixels (777,800 m²); this is **descriptive overlap**, not recall or model accuracy. The simple unsupervised flood-scene VH Otsu plus pre-flood darkening baseline marks 2.3545 km² and overlaps 370,700 m² of the UNOSAT flood polygons. Neither method has a defensible accuracy score here.

| Metric | Result | Reason |
|---|---|---|
| IoU, precision, recall, F1, confusion matrix | BLOCKED | No confirmed negative pixels or 20 August reference coverage footprint |
| Common evaluation area | 0 m² | `evaluation_mask.tif` deliberately excludes all pixels from formal scoring |
| Descriptive positive overlap | 777,800 m² | Valid SAR pixels intersecting rasterized UNOSAT flood polygons |

Sentinel-2 and Sentinel-1 were acquired about 4 h 38 min apart. Satellite mapping, preliminary UNOSAT interpretation, permanent water, no-data and the Radiance RTC input-domain shift all limit interpretation. The source UNOSAT layer says field validation is pending. No synthetic SFINCS result was used as reference.

Inputs, threshold and unscored metrics are machine-readable in `data/processed/module5/evaluation.json`; the five actual-data figures are in `results/module5/figures/`. Execute `conda run --no-capture-output -n floodtwin python scripts/module5/evaluate.py` to recompute the descriptive comparison from cached rasters.
