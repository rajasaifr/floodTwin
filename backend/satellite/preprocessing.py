"""Preprocessing required by the published Radiance v2 model card."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio

MEAN = np.array([-12.577, -20.265], dtype="float32")[:, None, None]
STD = np.array([5.176, 5.870], dtype="float32")[:, None, None]


def load_sar_db(path: Path) -> tuple[np.ndarray, np.ndarray, dict]:
    with rasterio.open(path) as source:
        if source.count != 2 or source.crs is None:
            raise ValueError("Sentinel input requires two georeferenced VV/VH bands")
        if tuple(source.descriptions) != ("VV", "VH"):
            raise ValueError("Sentinel band order must be VV, VH")
        if source.crs.to_epsg() != 32642:
            raise ValueError("Expected EPSG:32642 input for the unchanged Nowshera focus")
        data = source.read().astype("float32")
        valid = (source.dataset_mask() > 0) & np.isfinite(data).all(axis=0)
        if source.nodata is not None:
            valid &= (data != source.nodata).all(axis=0)
        profile = source.profile.copy()
        if not valid.any():
            raise ValueError("Sentinel input has no valid pixels")
        if np.nanmax(np.abs(data[:, valid])) > 1000:
            raise ValueError("Sentinel values do not resemble dB backscatter")
        return data, valid, profile


def normalize_sar(data_db: np.ndarray, valid: np.ndarray) -> np.ndarray:
    if data_db.ndim != 3 or data_db.shape[0] != 2 or valid.shape != data_db.shape[1:]:
        raise ValueError("Expected VV/VH array [2,H,W] and aligned valid mask")
    clipped = np.clip(np.nan_to_num(data_db, nan=0, posinf=20, neginf=-60), -60, 20)
    normalized = (clipped - MEAN) / STD
    normalized[:, ~valid] = 0
    if not np.isfinite(normalized).all():
        raise ValueError("Normalized SAR has nonfinite values")
    return normalized.astype("float32")


def window_starts(length: int, size: int = 224, stride: int = 112) -> list[int]:
    if length <= 0 or size <= 0 or not (0 < stride <= size):
        raise ValueError("Invalid sliding-window dimensions")
    if length <= size:
        return [0]
    starts = list(range(0, length - size + 1, stride))
    if starts[-1] != length - size:
        starts.append(length - size)
    return starts
