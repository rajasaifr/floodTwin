"""Geometry, missing-data, reproducibility and API tests for Module 6."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point, box

from backend.api.main import app
from backend.impact.service import (ImpactError, analyze, classify, classify_depth,
                                    depth_exposure, load_inventory, mask_polygons, read_layer, split_road)


def test_classification_geometry_and_missing_observation() -> None:
    wet, observed = box(0, 0, 10, 10), box(0, 0, 100, 100)
    assert classify(box(5, 5, 15, 15), wet, observed) == "intersecting_detected_water"
    assert classify(Point(20, 20), wet, observed, 20) == "near_detected_water"
    assert classify(Point(90, 90), wet, observed, 20) == "outside_detected_water"
    assert classify(Point(200, 200), wet, observed) == "outside_observation"
    assert classify_depth(.1, True) == "depth_threshold_exceeded"
    assert classify_depth(None, False) == "unknown"
    assert classify_depth(.01, True) == "below_depth_threshold"


def test_road_partition_length_and_empty_intersection() -> None:
    line = LineString([(-20, 5), (80, 5)])
    pieces = split_road(line, box(0, 0, 10, 10), box(-20, 0, 100, 100), 10)
    lengths = {key: part.length for key, part in pieces}
    assert sum(lengths.values()) == pytest.approx(line.length)
    assert lengths["intersecting_detected_water"] == pytest.approx(10, abs=.01)
    assert lengths["near_detected_water"] == pytest.approx(20, abs=.01)
    assert classify(Point(10, 10), box(200, 200, 210, 210), box(0, 0, 100, 100)) == "outside_detected_water"


def test_raster_mask_nodata_and_inventory_crs(tmp_path: Path) -> None:
    mask = tmp_path / "mask.tif"
    profile = {"driver": "GTiff", "height": 2, "width": 2, "count": 1, "dtype": "uint8",
               "crs": "EPSG:32642", "transform": from_origin(0, 20, 10, 10), "nodata": 255}
    with rasterio.open(mask, "w", **profile) as out:
        out.write(np.array([[1, 0], [255, 0]], dtype="uint8"), 1)
    wet, observed, stats = mask_polygons(mask)
    assert stats["detected_pixels"] == 1 and stats["valid_pixels"] == 3
    assert not observed.covers(Point(5, 5))
    assert wet.covers(Point(5, 15))
    depth = tmp_path / "depth.tif"
    with rasterio.open(depth, "w", **{**profile, "dtype": "float32", "nodata": -9999}) as out:
        out.write(np.array([[0.1, 0], [-9999, 0]], dtype="float32"), 1)
        out.update_tags(units="m")
    assert depth_exposure(box(1, 11, 9, 19), depth)["exposure_class"] == "depth_threshold_exceeded"
    assert depth_exposure(box(11, 11, 19, 19), depth)["exposure_class"] == "below_depth_threshold"
    inventory = tmp_path / "roads.geojson"
    gpd.GeoDataFrame({"osm_id": ["w1"], "geometry": [LineString([(71.95, 34.01), (71.96, 34.02)])]},
                     crs="EPSG:4326").to_file(inventory, driver="GeoJSON")
    loaded = load_inventory(inventory, box(-1, -1, 2000000, 10000000), kind="road")
    assert loaded.crs.to_epsg() == 32642 and len(loaded) == 1
    assert loaded.geometry.length.iloc[0] > 1000
    with pytest.raises(ImpactError, match="Missing infrastructure"):
        load_inventory(tmp_path / "absent.geojson", box(0, 0, 1, 1), kind="road")


def test_actual_api_and_reproducible_cached_analysis() -> None:
    root = Path(__file__).resolve().parents[2]
    summary_path = root / "data/processed/module6/impact_summary.json"
    if not summary_path.is_file():
        pytest.skip("Generate actual Module 6 outputs first")
    before = hashlib.sha256(summary_path.read_bytes()).hexdigest()
    summary = analyze(root)
    assert hashlib.sha256(summary_path.read_bytes()).hexdigest() == before
    assert sum(summary["roads_length_km_by_class"].values()) == pytest.approx(83.355, abs=.005)
    client = TestClient(app)
    assert client.get("/impact/status").json()["status"] == "ready_exploratory"
    assert client.get("/impact/summary").status_code == 200
    roads = client.get("/impact/roads")
    assert roads.status_code == 200 and roads.json()["type"] == "FeatureCollection"
    facilities = client.get("/impact/facilities")
    assert facilities.status_code == 200 and facilities.json()["type"] == "FeatureCollection"
    assert len(read_layer("road_segments")["features"]) == summary["inventory"]["road_segments"]
    with pytest.raises(ImpactError, match="Unknown impact layer"):
        read_layer("../../secret")
