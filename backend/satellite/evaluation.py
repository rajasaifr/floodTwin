"""Pixel metrics only when a valid positive-and-negative comparison mask exists."""
from __future__ import annotations

import numpy as np
from rasterio.features import rasterize


def rasterize_positives(geometries, shape: tuple[int, int], transform) -> np.ndarray:
    """Rasterize known-positive geometries; zero outside remains unknown."""
    if len(shape) != 2 or min(shape) <= 0:
        raise ValueError("Invalid reference grid shape")
    return rasterize(((geometry, 1) for geometry in geometries), out_shape=shape,
                     transform=transform, fill=0, dtype="uint8", all_touched=False)


def confusion_metrics(predicted: np.ndarray, reference: np.ndarray,
                      valid: np.ndarray, cell_area_m2: float) -> dict:
    if predicted.shape != reference.shape or predicted.shape != valid.shape:
        raise ValueError("Prediction, reference and evaluation mask must align")
    if not np.isfinite(cell_area_m2) or cell_area_m2 <= 0 or not valid.any():
        raise ValueError("A positive cell area and nonempty confirmed evaluation mask are required")
    pred = predicted.astype(bool) & valid
    ref = reference.astype(bool) & valid
    tp = int(np.count_nonzero(pred & ref))
    fp = int(np.count_nonzero(pred & ~ref & valid))
    fn = int(np.count_nonzero(~pred & ref & valid))
    tn = int(np.count_nonzero(~pred & ~ref & valid))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    iou = tp / (tp + fp + fn) if tp + fp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {"confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
            "iou": iou, "precision": precision, "recall": recall, "f1": f1,
            "predicted_area_m2": int(pred.sum()) * cell_area_m2,
            "reference_area_m2": int(ref.sum()) * cell_area_m2,
            "common_evaluation_area_m2": int(valid.sum()) * cell_area_m2}
