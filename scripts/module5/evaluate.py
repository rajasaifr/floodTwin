"""Measure descriptive same-day overlap; block unsupported accuracy metrics."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import rasterio

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "processed" / "module5"


def otsu_threshold(values: np.ndarray, bins: int = 256) -> float:
    """Unsupervised histogram threshold; never fitted to UNOSAT labels."""
    finite = values[np.isfinite(values)]
    if finite.size < 2:
        raise ValueError("At least two finite backscatter samples required")
    histogram, edges = np.histogram(finite, bins=bins)
    centers = (edges[:-1] + edges[1:]) / 2
    probability = histogram / histogram.sum()
    cumulative = np.cumsum(probability)
    cumulative_mean = np.cumsum(probability * centers)
    total_mean = cumulative_mean[-1]
    between = (total_mean * cumulative - cumulative_mean) ** 2 / np.maximum(cumulative * (1 - cumulative), 1e-12)
    return float(centers[np.argmax(between[:-1])])


def main() -> None:
    with rasterio.open(OUT / "flood_mask.tif") as predicted, rasterio.open(OUT / "reference_flood.tif") as reference, rasterio.open(OUT / "evaluation_mask.tif") as evaluation, rasterio.open(ROOT / "data" / "raw" / "module5" / "sentinel1_flood.tif") as flood, rasterio.open(ROOT / "data" / "raw" / "module5" / "sentinel1_preflood.tif") as pre:
        rasters = (reference, evaluation, flood, pre)
        if any(item.crs != predicted.crs or item.transform != predicted.transform or item.shape != predicted.shape for item in rasters):
            raise RuntimeError("Satellite/reference grids are not aligned")
        valid = predicted.dataset_mask() > 0
        detection = predicted.read(1) == 1
        reference_flood = reference.read(1) == 1
        if np.any(evaluation.read(1)[valid] != 0):
            raise RuntimeError("Evaluation mask unexpectedly contains presumed dry pixels")
        flood_vh = flood.read(2)
        pre_vh = pre.read(2)
        threshold = otsu_threshold(flood_vh[valid])
        baseline = valid & (flood_vh < threshold) & (pre_vh >= threshold)
        with rasterio.open(OUT / "otsu_change_baseline.tif", "w", **{**predicted.profile, "nodata": 255,
            "dtype": "uint8", "compress": "deflate", "tiled": True}) as destination:
            destination.write(np.where(valid, baseline.astype("uint8"), 255), 1)
            destination.write_mask((valid * 255).astype("uint8"))
            destination.update_tags(method="VH Otsu on flood scene; pre VH >= same threshold", threshold_db=threshold)
        cell_area = abs(predicted.transform.a * predicted.transform.e)
        record = {"status": "BLOCKED: local accuracy metrics cannot be computed defensibly",
                  "reason": "UNOSAT 20 August package has no analysis-coverage layer; outside flood polygons is not confirmed dry. Sentinel-2 and Sentinel-1 acquisitions differ by about 4 h 38 min, and RTC gamma0 differs from the model training domain.",
                  "iou": None, "precision": None, "recall": None, "f1": None,
                  "confusion_matrix": None, "common_evaluation_area_m2": 0,
                  "model_threshold": 0.25, "predicted_water_area_m2": int(detection.sum() * cell_area),
                  "reference_flood_area_m2": int(reference_flood.sum() * cell_area),
                  "descriptive_overlap_area_m2": int(np.count_nonzero(detection & reference_flood & valid) * cell_area),
                  "descriptive_reference_coverage_fraction": float(np.count_nonzero(detection & reference_flood & valid) / max(reference_flood.sum(), 1)),
                  "otsu_vh_threshold_db": threshold,
                  "otsu_pre_to_flood_darkening_area_m2": int(baseline.sum() * cell_area),
                  "otsu_descriptive_overlap_area_m2": int(np.count_nonzero(baseline & reference_flood) * cell_area),
                  "note": "Overlap is descriptive, not an accuracy score or independent benchmark"}
    (OUT / "evaluation.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
