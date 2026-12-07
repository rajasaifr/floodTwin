"""Batched, overlapping inference with spatial averaging."""
from __future__ import annotations

import numpy as np
import torch

from backend.satellite.preprocessing import window_starts


def infer_probability(model, normalized: np.ndarray, valid: np.ndarray,
                      device: str, batch_size: int = 4, size: int = 224,
                      stride: int = 112) -> np.ndarray:
    if normalized.shape[0] != 2 or normalized.shape[1:] != valid.shape or batch_size <= 0:
        raise ValueError("Invalid normalized imagery, mask or batch size")
    height, width = valid.shape
    padded = np.zeros((2, max(size, height), max(size, width)), dtype="float32")
    padded[:, :height, :width] = normalized
    total = np.zeros(padded.shape[1:], dtype="float64")
    counts = np.zeros_like(total)
    windows = [(r, c) for r in window_starts(padded.shape[1], size, stride)
                    for c in window_starts(padded.shape[2], size, stride)]
    model.eval()
    with torch.inference_mode():
        for offset in range(0, len(windows), batch_size):
            batch = windows[offset:offset + batch_size]
            chips = np.stack([padded[:, r:r + size, c:c + size] for r, c in batch])
            scores = torch.sigmoid(model(torch.from_numpy(chips).to(device))).cpu().numpy()[:, 0]
            if scores.shape != (len(batch), size, size) or not np.isfinite(scores).all():
                raise RuntimeError("Radiance produced invalid patch probabilities")
            for (r, c), patch in zip(batch, scores):
                total[r:r + size, c:c + size] += patch
                counts[r:r + size, c:c + size] += 1
    probability = (total[:height, :width] / counts[:height, :width]).astype("float32")
    if not np.isfinite(probability).all() or probability.min() < 0 or probability.max() > 1:
        raise RuntimeError("Invalid recombined probability raster")
    probability[~valid] = -9999
    return probability
