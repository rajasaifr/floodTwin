"""Satellite-model exposure transfer to road graph edges."""
from __future__ import annotations

from pathlib import Path

from shapely.geometry import LineString

from backend.impact.service import mask_polygons


def load_exposure_zones(mask_path: Path, near_m: float = 30.0):
    if near_m < 0 or near_m > 1000:
        raise ValueError("Near distance must be in [0, 1000] m")
    water, coverage, metadata = mask_polygons(mask_path)
    return water.buffer(.001), water.buffer(near_m + .001), coverage, metadata


def classify_road_exposure(line: LineString, zones: tuple) -> dict:
    """Compute distinct direct/near/unknown lengths on a metric road edge."""
    direct_zone, near_zone, coverage, _ = zones
    length = line.length
    if length <= 0:
        raise ValueError("Road edge must have positive length")
    direct = line.intersection(direct_zone).length if line.intersects(direct_zone) else 0.0
    near_total = line.intersection(near_zone).length if line.intersects(near_zone) else 0.0
    covered = line.intersection(coverage).length if line.intersects(coverage) else 0.0
    direct = min(length, max(0.0, direct))
    near = min(length - direct, max(0.0, near_total - direct))
    unknown = min(length, max(0.0, length - covered))
    if direct > 1e-5:
        label = "potentially_exposed"
    elif near > 1e-5:
        label = "near_detected_water"
    elif unknown > 1e-5:
        label = "unknown"
    else:
        label = "no_detected_exposure"
    return {"exposure_class": label, "exposed_m": direct, "near_m": near,
            "unknown_m": unknown, "observed_m": covered}
