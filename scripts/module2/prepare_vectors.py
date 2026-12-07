"""Clip and clean OSM infrastructure, waterways, and dated UNOSAT reference extents."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import geopandas as gpd
from shapely import make_valid
from shapely.geometry import GeometryCollection, MultiLineString, MultiPolygon, Polygon
from shapely.ops import unary_union

from common import GEOGRAPHIC_CRS, METRIC_CRS, PROCESSED, RAW, ROOT, focus_area, now_utc, read_json, write_json
from osm_reader import read_osm, road_intersections

FACILITY_TYPES = {"hospital", "school", "clinic", "doctors", "fire_station", "police"}


def spatial_geometry(geometry, boundary, kind: str):
    clipped = make_valid(geometry).intersection(boundary)
    if clipped.is_empty:
        return None
    if kind == "line":
        pieces = [part for part in getattr(clipped, "geoms", [clipped]) if part.geom_type in ("LineString", "MultiLineString") and part.length > 0]
        return unary_union(pieces) if pieces else None
    if kind == "polygon":
        pieces = [part for part in getattr(clipped, "geoms", [clipped]) if part.geom_type in ("Polygon", "MultiPolygon") and part.area > 0]
        return unary_union(pieces) if pieces else None
    return clipped


def project_clip(geometry, boundary, kind: str):
    projected = gpd.GeoSeries([geometry], crs=GEOGRAPHIC_CRS).to_crs(METRIC_CRS).iloc[0]
    return spatial_geometry(projected, boundary, kind)


def save_features(name: str, records: list[dict]) -> int:
    if records:
        frame = gpd.GeoDataFrame(records, geometry="geometry", crs=METRIC_CRS)
    else:
        frame = gpd.GeoDataFrame({"geometry": []}, geometry="geometry", crs=METRIC_CRS)
    if not frame.empty and (frame.geometry.is_empty.any() or not frame.geometry.is_valid.all()):
        raise ValueError(f"Invalid output geometry: {name}")
    frame.to_file(PROCESSED / name, driver="GeoJSON")
    print(f"{name}: {len(frame)} features")
    return len(frame)


def prepare_osm() -> dict:
    focus = focus_area().geometry.iloc[0]
    focus_metric = gpd.GeoSeries([focus], crs=GEOGRAPHIC_CRS).to_crs(METRIC_CRS).iloc[0]
    domain = gpd.read_file(PROCESSED / "proposed_computational_domain.geojson").to_crs(METRIC_CRS).geometry.iloc[0]
    source_focus = ROOT / "data" / "module1" / "osm" / "C" / "extract.osm"
    focus_nodes, focus_tagged_nodes, focus_ways = read_osm(source_focus)
    _, _, domain_ways = read_osm(RAW / "osm_corridor.osm")
    roads, buildings, facilities, bridges = [], [], [], []
    for way in focus_ways:
        tags = way["tags"]
        if "highway" in tags:
            geom = project_clip(way["line"], focus_metric, "line")
            if geom is not None:
                item = {"osm_id": way["osm_id"], "highway": tags["highway"], "name": tags.get("name", ""),
                        "bridge": tags.get("bridge", ""), "length_m": round(geom.length, 3),
                        "tags_json": json.dumps(tags, ensure_ascii=False, sort_keys=True), "geometry": geom}
                roads.append(item)
                if tags.get("bridge") not in (None, "", "no"):
                    bridges.append(item.copy())
        if way["polygon"] is not None and "building" in tags:
            geom = project_clip(way["polygon"], focus_metric, "polygon")
            if geom is not None:
                buildings.append({"osm_id": way["osm_id"], "building": tags["building"],
                                  "area_m2": round(geom.area, 3),
                                  "tags_json": json.dumps(tags, ensure_ascii=False, sort_keys=True), "geometry": geom})
        if tags.get("amenity") in FACILITY_TYPES:
            original = way["polygon"] if way["polygon"] is not None else way["line"]
            geom = project_clip(original, focus_metric, "polygon" if way["polygon"] is not None else "line")
            if geom is not None:
                facilities.append({"osm_id": way["osm_id"], "amenity": tags["amenity"], "name": tags.get("name", ""),
                                   "tags_json": json.dumps(tags, ensure_ascii=False, sort_keys=True), "geometry": geom})
    for node in focus_tagged_nodes:
        if node["tags"].get("amenity") in FACILITY_TYPES:
            geom = project_clip(node["geometry"], focus_metric, "any")
            if geom is not None:
                facilities.append({"osm_id": node["osm_id"], "amenity": node["tags"]["amenity"],
                                   "name": node["tags"].get("name", ""),
                                   "tags_json": json.dumps(node["tags"], ensure_ascii=False, sort_keys=True), "geometry": geom})
    junctions = road_intersections(focus_nodes, focus_ways, focus)
    intersections = [{"osm_id": item["osm_id"], "degree": item["degree"],
                      "road_way_count": item["road_way_count"],
                      "geometry": gpd.GeoSeries([item["geometry"]], crs=GEOGRAPHIC_CRS).to_crs(METRIC_CRS).iloc[0]}
                     for item in junctions]
    counts = {}
    for name, records in (("roads_epsg32642.geojson", roads), ("road_intersections_epsg32642.geojson", intersections),
                          ("buildings_epsg32642.geojson", buildings), ("bridges_epsg32642.geojson", bridges),
                          ("critical_facilities_epsg32642.geojson", facilities)):
        counts[name] = save_features(name, records)

    kabul_records, drainage_records, bank_records = [], [], []
    raw_kabul = [way["line"] for way in domain_ways if way["tags"].get("waterway") == "river" and way["tags"].get("name:en") == "Kabul River"]
    if not raw_kabul:
        raise ValueError("Named Kabul River missing from OSM corridor extract")
    kabul_metric = gpd.GeoSeries([unary_union(raw_kabul)], crs=GEOGRAPHIC_CRS).to_crs(METRIC_CRS).iloc[0].intersection(domain)
    for way in domain_ways:
        tags = way["tags"]
        if "waterway" in tags:
            geom = project_clip(way["line"], domain, "line")
            if geom is not None:
                item = {"osm_id": way["osm_id"], "waterway": tags["waterway"], "name": tags.get("name", ""),
                        "name_en": tags.get("name:en", ""), "length_m": round(geom.length, 3),
                        "tags_json": json.dumps(tags, ensure_ascii=False, sort_keys=True), "geometry": geom}
                if tags.get("waterway") == "river" and tags.get("name:en") == "Kabul River":
                    kabul_records.append(item)
                else:
                    item["near_kabul_30m"] = bool(geom.distance(kabul_metric) <= 30)
                    drainage_records.append(item)
        if way["polygon"] is not None and (tags.get("waterway") == "riverbank" or
                                            (tags.get("natural") == "water" and tags.get("water") == "river")):
            geom = project_clip(way["polygon"], domain, "polygon")
            if geom is not None:
                bank_records.append({"osm_id": way["osm_id"], "area_m2": round(geom.area, 3),
                                     "name": tags.get("name", ""),
                                     "tags_json": json.dumps(tags, ensure_ascii=False, sort_keys=True), "geometry": geom})
    for name, records in (("kabul_river_centerline_epsg32642.geojson", kabul_records),
                          ("other_waterways_epsg32642.geojson", drainage_records),
                          ("mapped_river_water_areas_epsg32642.geojson", bank_records)):
        counts[name] = save_features(name, records)
    return {"counts": counts, "road_length_km": round(sum(item["length_m"] for item in roads) / 1000, 3),
            "kabul_centerline_length_km": round(sum(item["length_m"] for item in kabul_records) / 1000, 3),
            "other_waterway_length_km": round(sum(item["length_m"] for item in drainage_records) / 1000, 3),
            "potentially_connected_waterway_segments_30m": sum(item["near_kabul_30m"] for item in drainage_records),
            "facility_by_type": {kind: sum(item["amenity"] == kind for item in facilities) for kind in sorted(FACILITY_TYPES)},
            "waterway_types": {kind: sum(item["waterway"] == kind for item in drainage_records) for kind in sorted({item["waterway"] for item in drainage_records})}}


def polygon_parts(geometry):
    if geometry.geom_type == "Polygon":
        return [geometry]
    if geometry.geom_type == "MultiPolygon":
        return list(geometry.geoms)
    if geometry.geom_type == "GeometryCollection":
        return [part for child in geometry.geoms for part in polygon_parts(child)]
    return []


def prepare_flood() -> dict:
    source = ROOT / "data" / "reference" / "unosat_4175" / "FL20250818PAK_SHP"
    focus = focus_area().to_crs(METRIC_CRS).geometry.iloc[0]
    results = {}
    for date, sensor, filename in (("20250816", "HJ-2B", "HJ2B_20250816_FloodExtent_PK.shp"),
                                   ("20250820", "Sentinel-2", "S2_20250820_FloodExtent_PK.shp")):
        frame = gpd.read_file(source / filename).to_crs(METRIC_CRS)
        records = []
        for index, row in frame.iterrows():
            geometry = make_valid(row.geometry).intersection(focus)
            for part in polygon_parts(geometry):
                if part.area <= 0:
                    continue
                records.append({"source_feature": int(index), "observation_date": f"{date[:4]}-{date[4:6]}-{date[6:]}",
                                "sensor": sensor, "water_class": str(row.get("Water_Clas", "")),
                                "water_status": str(row.get("Water_Stat", "")),
                                "confidence": str(row.get("Confidence", "")),
                                "field_validation": str(row.get("Field_Vali", "")),
                                "area_m2_epsg32642": round(part.area, 3),
                                "source": "UNOSAT product 4175 FloodExtent", "geometry": part})
        output_name = f"unosat_flood_reference_{date}_epsg32642.geojson"
        count = save_features(output_name, records)
        area = sum(record["area_m2_epsg32642"] for record in records) / 1e6
        results[date] = {"feature_count": count, "area_km2": round(area, 4),
                         "focus_overlap_pct": round(100 * area * 1e6 / focus.area, 3),
                         "source_file": filename, "output_file": output_name}
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    osm = prepare_osm()
    flood = prepare_flood()
    write_json(PROCESSED / "vector_processing.json", {
        "processed_utc": now_utc(), "crs": METRIC_CRS, "osm": osm, "flood_reference": flood,
        "sources": {"focus_osm": read_json(ROOT / "data" / "module1" / "osm" / "C" / "source.json"),
                    "corridor_osm": read_json(RAW / "osm_corridor_source.json"),
                    "unosat": read_json(ROOT / "data" / "module1" / "unosat_source.json")["product"]},
        "limitations": ["Current OSM is not an August 2025 snapshot and is incomplete",
                        "Bridge count is bridge-tagged way segments, not surveyed structures",
                        "Mapped waterways and water polygons are not surveyed channel banks or bathymetry",
                        "30 m proximity of waterways is only a geometric connection candidate",
                        "UNOSAT polygons are preliminary observations, not water-depth truth"]})
    print(f"Kabul centerline {osm['kabul_centerline_length_km']} km; dated flood areas {flood}")


if __name__ == "__main__":
    main()
