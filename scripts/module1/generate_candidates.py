"""Calculate three Nowshera candidate metrics from UNOSAT and OSM geometry."""
from __future__ import annotations

import argparse
import csv
import xml.etree.ElementTree as ET
from collections import defaultdict

import geopandas as gpd
from shapely.geometry import Point, box, mapping
from shapely.ops import unary_union

from common import CANDIDATES, DATA, FLOOD_DIR, PROJECTED_CRS, write_json


def road_intersections(osm_file, boundary) -> int:
    root = ET.parse(osm_file).getroot()
    nodes = {n.get("id"): Point(float(n.get("lon")), float(n.get("lat"))) for n in root.findall("node")}
    neighbors = defaultdict(set)
    for way in root.findall("way"):
        if not any(t.get("k") == "highway" for t in way.findall("tag")):
            continue
        refs = [n.get("ref") for n in way.findall("nd")]
        for a, b in zip(refs[:-1], refs[1:]):
            neighbors[a].add(b)
            neighbors[b].add(a)
    return sum(len(adj) >= 3 and boundary.covers(nodes[node]) for node, adj in neighbors.items() if node in nodes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    flood20 = gpd.read_file(FLOOD_DIR / "S2_20250820_FloodExtent_PK.shp").to_crs(PROJECTED_CRS)
    flood16 = gpd.read_file(FLOOD_DIR / "HJ2B_20250816_FloodExtent_PK.shp").to_crs(PROJECTED_CRS)
    flood20_union = unary_union(flood20.geometry)
    flood16_union = unary_union(flood16.geometry)
    features, rows = [], []
    for key, candidate in CANDIDATES.items():
        bound_wgs = box(*candidate["bbox"])
        bound = gpd.GeoSeries([bound_wgs], crs=4326).to_crs(PROJECTED_CRS).iloc[0]
        base = DATA / "osm" / key
        if not (base / "extract.osm").exists():
            raise FileNotFoundError(f"Fetch OSM first: {base / 'extract.osm'}")
        roads = gpd.read_file(base / "roads.geojson").to_crs(PROJECTED_CRS)
        buildings = gpd.read_file(base / "buildings.geojson").to_crs(PROJECTED_CRS)
        facilities = gpd.read_file(base / "facilities.geojson").to_crs(PROJECTED_CRS)
        waterways = gpd.read_file(base / "waterways.geojson").to_crs(PROJECTED_CRS)
        roads = roads[roads.intersects(bound)].copy()
        buildings = buildings[buildings.intersects(bound)].copy()
        facilities = facilities[facilities.intersects(bound)].copy()
        waterways = waterways[waterways.intersects(bound)].copy()
        river = waterways[(waterways["waterway"] == "river") & waterways["name_en"].fillna("").str.contains("Kabul", case=False)] if not waterways.empty else waterways
        river_geom = unary_union(river.geometry) if not river.empty else None
        area = bound.area / 1e6
        flood20_clip = flood20_union.intersection(bound)
        flood16_clip = flood16_union.intersection(bound)
        road_geom = roads.geometry.intersection(bound) if not roads.empty else []
        road_km = sum(g.length for g in road_geom) / 1000
        bridges = int(((roads["bridge"].fillna("") != "") & (roads["bridge"] != "no")).sum()) if not roads.empty else 0
        hospitals = int((facilities["amenity"] == "hospital").sum()) if not facilities.empty else 0
        schools = int((facilities["amenity"] == "school").sum()) if not facilities.empty else 0
        flood_road_km = sum(g.intersection(flood20_clip).length for g in road_geom) / 1000
        flood16_road_km = sum(g.intersection(flood16_clip).length for g in road_geom) / 1000
        flooded_buildings = int(buildings.intersects(flood20_clip).sum()) if not buildings.empty else 0
        row = {
            "candidate": key, "name": candidate["name"], "bbox_epsg4326": ",".join(map(str, candidate["bbox"])),
            "area_km2": round(area, 4), "road_length_km": round(road_km, 3),
            "road_intersections": road_intersections(base / "extract.osm", bound_wgs),
            "buildings": len(buildings), "hospitals": hospitals, "schools": schools,
            "bridges": bridges, "flood_20250820_km2": round(flood20_clip.area / 1e6, 4),
            "flood_20250820_pct": round(100 * flood20_clip.area / bound.area, 3),
            "flood_20250816_km2": round(flood16_clip.area / 1e6, 4),
            "flooded_road_km_20250820": round(flood_road_km, 3),
            "flooded_road_km_20250816": round(flood16_road_km, 3),
            "flooded_buildings_20250820": flooded_buildings,
            "distance_to_kabul_river_m": round(bound.distance(river_geom), 1) if river_geom else "Unavailable",
            "osm_kabul_river_in_area": bool(river_geom and river_geom.intersects(bound)),
            "elevation_min_m": "Unavailable", "elevation_max_m": "Unavailable",
            "dem_coverage_pct": "Unavailable", "sentinel1_scenes": "Unavailable",
            "river_boundary_observation": "Unavailable",
        }
        rows.append(row)
        features.append({"type": "Feature", "properties": {"candidate": key, "name": candidate["name"]}, "geometry": mapping(bound_wgs)})
        print(key, row)
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / "candidate_metrics.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_json(DATA / "candidate_areas.geojson", {"type": "FeatureCollection", "features": features})


if __name__ == "__main__":
    main()
