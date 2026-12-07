"""Read-only integrity checks of actual Module 6 output layers."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.impact.service import SOURCE_CLASS  # noqa: E402


def validate(root: Path = ROOT) -> dict:
    out = root / "data/processed/module6"
    summary = json.loads((out / "impact_summary.json").read_text())
    assert summary["classification"] == SOURCE_CLASS
    layers = {name: gpd.read_file(out / f"{name}.geojson") for name in (
        "road_segments", "exposed_roads", "exposed_buildings", "exposed_facilities", "infrastructure_inventory")}
    for name, layer in layers.items():
        assert layer.crs.to_epsg() == 32642, name
        assert layer.geometry.is_valid.all() and not layer.geometry.is_empty.any(), name
    assert len(layers["road_segments"]) == summary["inventory"]["road_segments"]
    assert len(layers["infrastructure_inventory"]) == (summary["inventory"]["road_segments"] +
        summary["inventory"]["mapped_buildings"] + summary["inventory"]["mapped_facilities"] +
        summary["inventory"]["bridge_tagged_ways"] + summary["inventory"]["settlement_markers"])
    source_roads = gpd.read_file(root / "data/processed/module2/roads_epsg32642.geojson")
    assert np.isclose(layers["road_segments"].geometry.length.sum(), source_roads.geometry.length.sum(), atol=.1)
    assert np.isclose(sum(summary["roads_length_km_by_class"].values()) * 1000,
                      source_roads.geometry.length.sum(), atol=.1)
    assert len(layers["exposed_roads"]) == len(layers["road_segments"][
        layers["road_segments"]["exposure_class"].isin(["intersecting_detected_water", "near_detected_water"])])
    with rasterio.open(root / "data/processed/module5/flood_mask.tif") as mask:
        assert summary["raster"]["detected_pixels"] == int((mask.read(1) == 1).sum())
    for image in ("infrastructure_flood_map.png", "exposure_summary.png"):
        with Image.open(root / "results/module6" / image) as figure:
            figure.verify()
    return {"status": "PASS", "road_segments": len(layers["road_segments"]),
            "mapped_buildings": summary["inventory"]["mapped_buildings"],
            "mapped_facilities": summary["inventory"]["mapped_facilities"],
            "note": "Geometry and arithmetic checked; independent damage truth unavailable"}


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
