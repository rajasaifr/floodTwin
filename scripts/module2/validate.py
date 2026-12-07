"""Run all Module 2 geographic, provenance and readiness checks."""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import geometry_mask

from common import GEOGRAPHIC_CRS, METRIC_CRS, PROCESSED, RESULTS, ROOT, read_json

MAPS = ["terrain_elevation_hillshade.png", "slope_and_hillshade.png", "rivers_and_drainage.png",
        "roads_and_critical_infrastructure.png", "historical_flood_reference.png",
        "provisional_domain_and_boundaries.png"]
FOCUS_LAYERS = ["roads_epsg32642.geojson", "road_intersections_epsg32642.geojson",
                "buildings_epsg32642.geojson", "bridges_epsg32642.geojson",
                "critical_facilities_epsg32642.geojson", "unosat_flood_reference_20250816_epsg32642.geojson",
                "unosat_flood_reference_20250820_epsg32642.geojson"]
DOMAIN_LAYERS = ["kabul_river_centerline_epsg32642.geojson", "other_waterways_epsg32642.geojson",
                 "mapped_river_water_areas_epsg32642.geojson"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    failures = 0

    def report(status: str, label: str, detail: str = "") -> None:
        nonlocal failures
        failures += int(status == "FAIL")
        print(f"{status:4} {label}" + (f" — {detail}" if detail else ""))

    focus = gpd.read_file(ROOT / "data" / "study_area.geojson")
    selected = read_json(ROOT / "data" / "study_area_metadata.json")
    report("PASS" if str(focus.crs) == GEOGRAPHIC_CRS and list(focus.total_bounds) == selected["bbox_epsg4326_west_south_east_north"] else "FAIL",
           "Original Module 1 focus boundary unchanged")
    focus = focus.to_crs(METRIC_CRS)
    domain = gpd.read_file(PROCESSED / "proposed_computational_domain.geojson")
    report("PASS" if str(domain.crs) == GEOGRAPHIC_CRS and len(domain) == 1 and domain.geometry.iloc[0].is_valid else "FAIL",
           "Provisional domain GeoJSON and CRS")
    metric_domain = domain.to_crs(METRIC_CRS)
    report("PASS" if metric_domain.geometry.iloc[0].contains(focus.geometry.iloc[0]) else "FAIL", "Domain contains focus")
    domain_metadata = read_json(PROCESSED / "domain_metadata.json")
    margins = domain_metadata["approximate_axis_margins"]
    report("PASS" if all(value > 700 for value in margins.values()) else "FAIL", "Domain margins around focus", str(margins))

    dem = read_json(PROCESSED / "dem_processing.json")
    raster_names = ["elevation_epsg32642_30m.tif", "slope_degrees_epsg32642_30m.tif", "hillshade_epsg32642_30m.tif"]
    rasters = []
    for filename in raster_names:
        with rasterio.open(PROCESSED / filename) as src:
            values = src.read(1)
            rasters.append((src.crs.to_string(), src.transform, src.shape, src.res, src.nodata, values))
            report("PASS" if src.crs.to_string() == METRIC_CRS and all(abs(value - 30) < .001 for value in src.res) else "FAIL",
                   f"{filename} metric CRS and 30 m cells")
    elevation = rasters[0][-1]
    inside = geometry_mask(metric_domain.geometry, out_shape=elevation.shape, transform=rasters[0][1], invert=True)
    valid = inside & np.isfinite(elevation) & (elevation != rasters[0][4])
    coverage = 100 * valid.sum() / inside.sum()
    report("PASS" if coverage >= 99.9 and round(coverage, 5) == dem["coverage_inside_domain_pct"] else "FAIL",
           "DEM valid-pixel coverage inside domain", f"{coverage:.5f}%")
    report("PASS" if valid.sum() == dem["valid_inside_domain_pixels"] and inside.sum() == dem["inside_domain_pixels"] else "FAIL",
           "DEM pixel counts reproduce metadata")
    report("PASS" if elevation[valid].min() >= 0 and elevation[valid].max() < 8000 and
           abs(elevation[valid].min() - dem["elevation_min_m"]) < .01 and
           abs(elevation[valid].max() - dem["elevation_max_m"]) < .01 else "FAIL",
           "Elevation range plausible and reproducible", f"{elevation[valid].min():.2f}–{elevation[valid].max():.2f} m")
    report("PASS" if all(item[1:4] == rasters[0][1:4] for item in rasters[1:]) else "FAIL",
           "Slope and hillshade align with elevation")
    slope, hillshade = rasters[1][-1], rasters[2][-1]
    slope_valid = inside & (slope != rasters[1][4])
    shade_valid = inside & (hillshade != rasters[2][4])
    report("PASS" if slope_valid.sum() > .95 * inside.sum() and np.nanmin(slope[slope_valid]) >= 0 and
           np.nanmax(slope[slope_valid]) < 90 else "FAIL", "Slope raster valid and in degrees")
    report("PASS" if shade_valid.sum() == slope_valid.sum() and
           np.nanmin(hillshade[shade_valid]) >= 0 and np.nanmax(hillshade[shade_valid]) <= 255 else "FAIL",
           "Hillshade raster valid")
    with rasterio.open(PROCESSED / "dem_mosaic_epsg4326.tif") as source_mosaic:
        report("PASS" if source_mosaic.crs.to_string() == GEOGRAPHIC_CRS else "FAIL", "Source DEM mosaic EPSG:4326")
    tile_ok = True
    for record in dem["source_tile_windows"]:
        path = ROOT / record["local_window"]
        tile_ok &= path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"]
    report("PASS" if len(dem["source_tile_windows"]) == 4 and tile_ok else "FAIL", "Four cached DEM source windows and SHA-256 provenance")

    vector_meta = read_json(PROCESSED / "vector_processing.json")
    all_layers = {}
    for filename in FOCUS_LAYERS + DOMAIN_LAYERS:
        frame = gpd.read_file(PROCESSED / filename)
        all_layers[filename] = frame
        proper_crs = str(frame.crs) == METRIC_CRS
        valid_geometry = len(frame) > 0 and frame.geometry.is_valid.all() and not frame.geometry.is_empty.any()
        container = focus.geometry.iloc[0] if filename in FOCUS_LAYERS else metric_domain.geometry.iloc[0]
        clipped = all(container.buffer(.1).covers(geometry) for geometry in frame.geometry)
        report("PASS" if proper_crs and valid_geometry and clipped else "FAIL", f"{filename} CRS, validity, clipping", f"{len(frame)} features")
        expected = vector_meta["osm"]["counts"].get(filename)
        if expected is not None:
            report("PASS" if len(frame) == expected else "FAIL", f"{filename} feature count reproduces metadata")
    roads = all_layers["roads_epsg32642.geojson"]
    report("PASS" if roads["osm_id"].notna().all() and roads["tags_json"].notna().all() and
           abs(roads.geometry.length.sum() / 1000 - vector_meta["osm"]["road_length_km"]) < .002 else "FAIL",
           "Road IDs, source tags and lengths")
    river = all_layers["kabul_river_centerline_epsg32642.geojson"]
    report("PASS" if len(river) == 1 and abs(river.geometry.length.sum() / 1000 - vector_meta["osm"]["kabul_centerline_length_km"]) < .002 else "FAIL",
           "Named Kabul centerline length")
    boundary_points = gpd.read_file(PROCESSED / "provisional_boundary_candidates.geojson").to_crs(METRIC_CRS)
    report("PASS" if len(boundary_points) == 2 and all(river.geometry.iloc[0].distance(point) < 1 for point in boundary_points.geometry) and
           not boundary_points["is_gauge"].any() else "FAIL", "Two river-edge points clearly marked provisional")

    with (ROOT / "data" / "module1" / "candidate_metrics.csv").open(encoding="utf-8", newline="") as stream:
        module1 = next(row for row in csv.DictReader(stream) if row["candidate"] == "C")
    for date in ("20250816", "20250820"):
        filename = f"unosat_flood_reference_{date}_epsg32642.geojson"
        frame = all_layers[filename]
        area = frame.geometry.area.sum() / 1e6
        expected = float(module1[f"flood_{date[:4]}{date[4:6]}{date[6:]}_km2"])
        report("PASS" if abs(area - expected) < .001 and
               abs(area - vector_meta["flood_reference"][date]["area_km2"]) < .001 else "FAIL",
               f"UNOSAT {date} reference area matches Module 1", f"{area:.4f} km²")
    report("PASS" if all(all_layers[name]["osm_id"].notna().all() and all_layers[name]["tags_json"].notna().all()
                         for name in ("buildings_epsg32642.geojson", "bridges_epsg32642.geojson", "critical_facilities_epsg32642.geojson")) else "FAIL",
           "Infrastructure IDs and source tags retained")

    hydraulic = read_json(PROCESSED / "hydraulic_boundary_inventory.json")
    report("PASS" if hydraulic["measured_discharge"]["status"] == "available_daily_snapshots_only" and
           len(hydraulic["measured_discharge"]["times"]) == 6 else "FAIL", "FFD observations classified as daily snapshots")
    needs = hydraulic["required_for_river_simulation"]
    report("PASS" if needs["upstream_discharge_hydrograph"]["status"] == "missing" and
           needs["downstream_water_level_hydrograph"]["status"] == "missing" and
           needs["stage_discharge_rating_curve"]["status"] == "missing" else "FAIL", "Missing hydraulic inputs explicitly reported")
    report("SKIP", "Observed boundary hydrograph and stage", "not publicly obtained; Module 3 run remains gated")

    for filename in MAPS:
        path = RESULTS / filename
        report("PASS" if path.is_file() and path.stat().st_size > 10_000 else "FAIL", f"Map {filename}")
    for filename in ("MODULE2_GEOGRAPHIC_DATA.md", "MODULE2_HYDRAULIC_DATA.md", "MODULE2_DOMAIN_FEASIBILITY.md"):
        report("PASS" if (ROOT / "docs" / filename).is_file() else "FAIL", f"Report {filename}")
    report("PASS" if (PROCESSED / "osm_corridor_source.json").exists() or (ROOT / "data" / "raw" / "module2" / "osm_corridor_source.json").exists() else "FAIL",
           "OSM corridor provenance present")
    print(f"Module 2 validation: {failures} FAIL")
    return failures


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
