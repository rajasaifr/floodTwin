"""Bounded read-only visualization adapters for saved FloodTwin artifacts."""
from __future__ import annotations

import io
import json
from functools import lru_cache
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
import rasterio.warp
from rasterio.enums import Resampling
from rasterio.transform import array_bounds
import xarray as xr
from PIL import Image

from backend.simulation.service import ROOT, RUN_ROOT, SimulationError

VECTOR_FILES = {
    "study_area": ROOT / "data/study_area.geojson",
    "river": ROOT / "data/processed/module2/kabul_river_centerline_epsg32642.geojson",
    "waterways": ROOT / "data/processed/module2/other_waterways_epsg32642.geojson",
    "roads": ROOT / "data/processed/module2/roads_epsg32642.geojson",
    "buildings": ROOT / "data/processed/module2/buildings_epsg32642.geojson",
    "facilities": ROOT / "data/processed/module2/critical_facilities_epsg32642.geojson",
    "satellite_water": ROOT / "data/processed/module5/flood_polygons.geojson",
    "unosat_16": ROOT / "data/processed/module2/unosat_flood_reference_20250816_epsg32642.geojson",
    "unosat_20": ROOT / "data/processed/module2/unosat_flood_reference_20250820_epsg32642.geojson",
    "exposed_roads": ROOT / "data/processed/module6/exposed_roads.geojson",
    "exposed_buildings": ROOT / "data/processed/module6/exposed_buildings.geojson",
    "exposed_facilities": ROOT / "data/processed/module6/exposed_facilities.geojson",
    "rescue_locations": ROOT / "data/processed/module8/rescue_locations.geojson",
}
RASTERS = {
    "satellite_vv": ROOT / "data/raw/module5/sentinel1_flood.tif",
    "satellite_probability": ROOT / "data/processed/module5/flood_probability.tif",
    "satellite_mask": ROOT / "data/processed/module5/flood_mask.tif",
}
MAX_FEATURES = 5000


@lru_cache(maxsize=20)
def layer(name: str) -> dict:
    if name not in VECTOR_FILES:
        raise KeyError("Unknown dashboard layer")
    path = VECTOR_FILES[name]
    if not path.is_file():
        raise FileNotFoundError(name)
    frame = gpd.read_file(path)
    if frame.crs is None:
        raise ValueError(f"{name} has no CRS")
    if len(frame) > MAX_FEATURES:
        raise ValueError(f"{name} exceeds the bounded feature limit")
    frame = frame.to_crs(4326)
    # Return only simple JSON-compatible properties; keep OSM IDs.
    for column in frame.columns:
        if column != "geometry":
            frame[column] = frame[column].map(lambda value: value if isinstance(value, (str, int, float, bool, type(None))) else str(value))
    output = json.loads(frame.to_json(drop_id=True))
    output["metadata"] = {"layer": name, "source": str(path.relative_to(ROOT)).replace('\\', '/'),
                          "features": len(frame), "crs": "EPSG:4326",
                          "classification": "exploratory_ai_detected" if name.startswith("exposed") or name == "satellite_water" else "mapped_source"}
    return output


@lru_cache(maxsize=4)
def raster_image(name: str) -> tuple[bytes, dict]:
    if name not in RASTERS:
        raise KeyError("Unknown dashboard raster")
    path = RASTERS[name]
    with rasterio.open(path) as ds:
        if ds.crs is None:
            raise ValueError("Raster has no CRS")
        if name == "satellite_vv" and (ds.count < 2 or ds.descriptions[:2] != ("VV", "VH")):
            raise ValueError("Sentinel-1 VV/VH bands are unavailable or out of order")
        transform, width, height = rasterio.warp.calculate_default_transform(
            ds.crs, "EPSG:4326", ds.width, ds.height, *ds.bounds)
        values = np.full((height, width), -9999, dtype=np.float32)
        rasterio.warp.reproject(source=rasterio.band(ds, 1), destination=values,
            src_transform=ds.transform, src_crs=ds.crs, src_nodata=ds.nodata,
            dst_transform=transform, dst_crs="EPSG:4326", dst_nodata=-9999,
            resampling=Resampling.nearest if name == "satellite_mask" else Resampling.bilinear)
        west, south, east, north = array_bounds(height, width, transform)
        valid = np.isfinite(values) & (values != -9999)
        if name == "satellite_vv":
            valid &= values > 0
            db = np.full(values.shape, -30, dtype=float)
            db[valid] = 10 * np.log10(values[valid])
            gray = (np.clip((db + 30) / 30, 0, 1) * 235 + 12).astype(np.uint8)
            rgba = np.dstack([gray, gray, gray, valid.astype(np.uint8) * 235])
        if name == "satellite_mask":
            alpha = (valid & (values > 0)).astype(np.uint8) * 175
            rgba = np.dstack([np.full(values.shape, 16, np.uint8), np.full(values.shape, 184, np.uint8),
                              np.full(values.shape, 235, np.uint8), alpha])
        elif name == "satellite_probability":
            scaled = np.clip(values.astype(float), 0, 1)
            rgba = (plt.get_cmap("turbo")(scaled) * 255).astype(np.uint8)
            rgba[..., 3] = np.where(valid, np.clip(scaled * 210, 0, 210), 0).astype(np.uint8)
        buf = io.BytesIO()
        Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG")
        return buf.getvalue(), {"bounds": [west, south, east, north], "crs": "EPSG:4326",
                                 "classification": "observed_sentinel1_rtc" if name == "satellite_vv" else "exploratory_pretrained_satellite_detection",
                                 "source": str(path.relative_to(ROOT)).replace('\\', '/'),
                                 "resampling": "nearest" if name == "satellite_mask" else "bilinear",
                                 "rendering": "VV RTC linear gamma0 converted to dB and stretched [-30,0]" if name == "satellite_vv" else "model output"}


def latest_smoke_run() -> dict | None:
    candidates = []
    if RUN_ROOT.exists():
        for manifest in RUN_ROOT.glob("*/run_manifest.json"):
            try:
                info = json.loads(manifest.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if info.get("status") == "complete" and (manifest.parent / "sfincs_map.nc").is_file():
                candidates.append((manifest.stat().st_mtime, info["run_id"]))
    if not candidates:
        return None
    run_id = max(candidates)[1]
    return {"run_id": run_id, "classification": "synthetic_technical_test_only", "steps": frame_count(RUN_ROOT / run_id / "sfincs_map.nc")}


def frame_count(path: Path) -> int:
    with xr.open_dataset(path) as ds:
        return int(ds.sizes.get("time", 0))


def synthetic_frame(kind: str, index: int) -> dict:
    if kind == "smoke":
        latest = latest_smoke_run()
        if latest is None:
            raise FileNotFoundError("No completed synthetic smoke run")
        path = RUN_ROOT / latest["run_id"] / "sfincs_map.nc"
    elif kind in ("baseline", "barrier", "difference"):
        marker = ROOT / "results/module4/latest_job.json"
        if not marker.is_file():
            raise FileNotFoundError("No saved barrier comparison")
        job_id = json.loads(marker.read_text(encoding="utf-8"))["job_id"]
        if not isinstance(job_id, str) or len(job_id) != 32 or any(c not in "0123456789abcdef" for c in job_id):
            raise ValueError("Invalid saved comparison ID")
        base = ROOT / "results/module4" / job_id
        path = base / ("baseline" if kind == "baseline" else "barrier") / "sfincs_map.nc"
    else:
        raise KeyError("Unknown synthetic frame kind")
    if not path.is_file():
        raise FileNotFoundError("SFINCS NetCDF output is missing")
    with xr.open_dataset(path) as ds:
        count = int(ds.sizes.get("time", 0))
        if not 0 <= index < count:
            raise IndexError(f"Frame must be between 0 and {count - 1}")
        depth = ds["h"].isel(time=index).values.astype(float)
        if kind == "difference":
            with xr.open_dataset(base / "baseline/sfincs_map.nc") as baseline:
                reference = baseline["h"].isel(time=index).values.astype(float)
            depth = depth - reference
        if not np.isfinite(depth).all():
            raise ValueError("Non-finite synthetic frame")
        return {"kind": kind, "index": index, "steps": count, "values": np.round(depth, 4).tolist(),
                "min_m": float(np.min(depth)), "max_m": float(np.max(depth)),
                "classification": "synthetic_technical_test_only", "crs": "artificial_grid_not_georeferenced_for_nowshera",
                "warning": "Synthetic Technical Demonstration: Not a Nowshera Flood Forecast."}


def comparison_summary() -> dict:
    marker = ROOT / "results/module4/latest_job.json"
    if not marker.is_file():
        raise FileNotFoundError("No saved barrier comparison")
    job_id = json.loads(marker.read_text(encoding="utf-8"))["job_id"]
    if not isinstance(job_id, str) or len(job_id) != 32 or any(c not in "0123456789abcdef" for c in job_id):
        raise ValueError("Invalid saved comparison ID")
    path = ROOT / "results/module4" / job_id / "comparison/summary.json"
    return json.loads(path.read_text(encoding="utf-8"))
