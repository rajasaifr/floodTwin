"""Shared paths and geometry for Module 2."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "module2"
PROCESSED = ROOT / "data" / "processed" / "module2"
RESULTS = ROOT / "results" / "module2"
METRIC_CRS = "EPSG:32642"
GEOGRAPHIC_CRS = "EPSG:4326"
OSM_URL = "https://api.openstreetmap.org/api/0.6/map"
OSM_CORRIDOR_BBOX = [71.895, 33.990, 72.030, 34.070]
DEM_BASE = "https://copernicus-dem-30m.s3.amazonaws.com"


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def focus_area() -> gpd.GeoDataFrame:
    area = gpd.read_file(ROOT / "data" / "study_area.geojson")
    if str(area.crs) != GEOGRAPHIC_CRS or len(area) != 1 or not area.geometry.iloc[0].is_valid:
        raise ValueError("Module 1 focus area is missing or invalid")
    return area


def dem_tile_url(lat: int, lon: int) -> str:
    latitude = f"N{lat:02d}" if lat >= 0 else f"S{abs(lat):02d}"
    longitude = f"E{lon:03d}" if lon >= 0 else f"W{abs(lon):03d}"
    name = f"Copernicus_DSM_COG_10_{latitude}_00_{longitude}_00_DEM"
    return f"{DEM_BASE}/{name}/{name}.tif"
