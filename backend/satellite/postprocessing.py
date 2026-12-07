"""Georeferenced probability, mask and vector output."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.warp import transform_geom


def write_outputs(probability: np.ndarray, valid: np.ndarray, profile: dict,
                  output: Path, threshold: float = 0.25) -> dict:
    if not 0 < threshold < 1 or probability.shape != valid.shape:
        raise ValueError("Invalid threshold or raster shape")
    if not np.isfinite(probability[valid]).all() or np.any((probability[valid] < 0) | (probability[valid] > 1)):
        raise ValueError("Probability values must be finite in [0,1]")
    output.mkdir(parents=True, exist_ok=True)
    base = {**profile, "count": 1, "height": valid.shape[0], "width": valid.shape[1],
            "compress": "deflate", "tiled": True, "driver": "GTiff"}
    prob_path = output / "flood_probability.tif"
    with rasterio.open(prob_path, "w", **{**base, "dtype": "float32", "nodata": -9999.0}) as dst:
        dst.write(np.where(valid, probability, -9999).astype("float32"), 1)
        dst.write_mask((valid * 255).astype("uint8"))
        dst.update_tags(classification="pretrained_Radiance_v2_RTC_domain_shift", threshold=threshold)
    binary = valid & (probability >= threshold)
    mask_path = output / "flood_mask.tif"
    with rasterio.open(mask_path, "w", **{**base, "dtype": "uint8", "nodata": 255}) as dst:
        dst.write(np.where(valid, binary.astype("uint8"), 255), 1)
        dst.write_mask((valid * 255).astype("uint8"))
        dst.update_tags(classification="pretrained_Radiance_v2_RTC_domain_shift", threshold=threshold)
    features = []
    for geom, value in shapes(binary.astype("uint8"), mask=binary, transform=profile["transform"]):
        if value == 1:
            geographic = transform_geom(str(profile["crs"]), "EPSG:4326", geom)
            features.append({"type": "Feature", "geometry": geographic,
                             "properties": {"class": "model_detected_water", "threshold": threshold,
                                            "classification": "exploratory_RTC_domain_shift"}})
    polygon_path = output / "flood_polygons.geojson"
    polygon_path.write_text(json.dumps({"type": "FeatureCollection", "features": features}) + "\n", encoding="utf-8")
    resolution_area = abs(profile["transform"].a * profile["transform"].e)
    return {"probability_raster": str(prob_path), "mask_raster": str(mask_path),
            "polygons": str(polygon_path), "polygon_count": len(features),
            "valid_pixels": int(valid.sum()), "detected_pixels": int(binary.sum()),
            "detected_area_m2": float(binary.sum() * resolution_area), "threshold": threshold}
