"""Validate saved focus area against independent source geometry and metadata."""
from __future__ import annotations

import csv
import sys

import geopandas as gpd
from shapely.geometry import shape
from shapely.ops import unary_union

from common import CANDIDATES, DATA, FLOOD_DIR, PROJECTED_CRS, ROOT, read_json


def main() -> None:
    errors = 0

    def report(ok: bool, label: str, detail: str = "") -> None:
        nonlocal errors
        print(f"{'PASS' if ok else 'FAIL'} {label}" + (f": {detail}" if detail else ""))
        errors += int(not ok)

    document = read_json(ROOT / "data" / "study_area.geojson")
    metadata = read_json(ROOT / "data" / "study_area_metadata.json")
    features = document.get("features", [])
    report(len(features) == 1 and document.get("type") == "FeatureCollection", "GeoJSON feature collection")
    boundary = shape(features[0]["geometry"])
    report(boundary.is_valid and not boundary.is_empty, "Valid polygon")
    report(document.get("crs", {}).get("properties", {}).get("name") == "EPSG:4326", "GeoJSON CRS EPSG:4326")
    key = metadata["candidate"]
    report(list(boundary.bounds) == CANDIDATES[key]["bbox"], "Boundary equals selected candidate")
    analysis = gpd.read_file(FLOOD_DIR / "HJ2B_20250816_AnalysisExtent_PK.shp").to_crs(4326)
    report(unary_union(analysis.geometry).covers(boundary), "Within UNOSAT 16 Aug analysis footprint")
    projected = gpd.GeoSeries([boundary], crs=4326).to_crs(PROJECTED_CRS).iloc[0]
    report(abs(projected.area / 1e6 - metadata["area_km2_epsg32642"]) < .001, "Projected area reproduces metadata")
    roads = gpd.read_file(DATA / "osm" / key / "roads.geojson").to_crs(PROJECTED_CRS)
    report(roads.intersects(projected).any(), "OSM roads overlap area")
    river = gpd.read_file(DATA / "osm" / key / "waterways.geojson").to_crs(PROJECTED_CRS)
    report(((river["waterway"] == "river") & river["name_en"].fillna("").str.contains("Kabul", case=False) & river.intersects(projected)).any(), "Mapped Kabul River crosses area")
    with (DATA / "candidate_metrics.csv").open(encoding="utf-8", newline="") as stream:
        row = next(row for row in csv.DictReader(stream) if row["candidate"] == key)
    for date, field, filename in (("16 Aug", "flood_20250816_km2", "HJ2B_20250816_FloodExtent_PK.shp"), ("20 Aug", "flood_20250820_km2", "S2_20250820_FloodExtent_PK.shp")):
        flood = gpd.read_file(FLOOD_DIR / filename).to_crs(PROJECTED_CRS)
        overlap = unary_union(flood.geometry).intersection(projected).area / 1e6
        report(overlap > 0, f"UNOSAT {date} flood overlap", f"{overlap:.4f} km²")
        report(abs(overlap - float(row[field])) < .001, f"UNOSAT {date} area reproduces CSV")
    dem = read_json(DATA / "dem_coverage.json")["candidates"][key]
    report(dem["coverage_pct"] == 100 and dem["min_m"] < dem["max_m"], "DEM preview valid coverage")
    sar = read_json(DATA / "sentinel1_coverage.json")["candidates"][key]
    report(sar["scene_count"] >= 2, "Sentinel-1 scenes available", f"{sar['scene_count']} metadata records")
    river_data = read_json(DATA / "river_data.json")
    report(river_data["ffd_observations"]["count"] >= 1 and metadata["dataset_coverage"]["river_water_level"] == "Unavailable", "River observation and stage limitation documented")
    road_km = sum(g.intersection(projected).length for g in roads.geometry) / 1000
    report(abs(road_km - float(row["road_length_km"])) < .002, "Road length reproduces CSV", f"{road_km:.3f} km")
    buildings = gpd.read_file(DATA / "osm" / key / "buildings.geojson").to_crs(PROJECTED_CRS)
    report(int(buildings.intersects(projected).sum()) == int(row["buildings"]), "Building count reproduces CSV")
    facilities = gpd.read_file(DATA / "osm" / key / "facilities.geojson").to_crs(PROJECTED_CRS)
    for kind, field in (("hospital", "hospitals"), ("school", "schools")):
        count = int(((facilities["amenity"] == kind) & facilities.intersects(projected)).sum())
        report(count == int(row[field]), f"{kind.title()} count reproduces CSV")
    report(all((ROOT / "results" / "module1" / name).is_file() for name in ("candidate_comparison.png", "flood_infrastructure_map.png", "elevation_map.png")), "All three source-backed maps present")
    print(f"Validation: {errors} FAIL")
    return errors


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
