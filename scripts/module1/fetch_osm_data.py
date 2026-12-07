"""Fetch small current OSM extracts from the official OSM API and parse them."""
from __future__ import annotations

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

import geopandas as gpd
import requests
from shapely.geometry import LineString, Point, Polygon

from common import CANDIDATES, DATA, now_utc, write_json

OSM_API = "https://api.openstreetmap.org/api/0.6/map"


def parse_osm(path: Path) -> dict[str, gpd.GeoDataFrame]:
    tree = ET.parse(path)
    root = tree.getroot()
    nodes = {n.get("id"): (float(n.get("lon")), float(n.get("lat"))) for n in root.findall("node")}
    output: dict[str, list[dict]] = {k: [] for k in ("roads", "buildings", "facilities", "waterways")}

    def add_facility(osm_id: str, tags: dict, geom: object) -> None:
        if tags.get("amenity") in {"hospital", "school", "clinic", "doctors", "fire_station", "police"}:
            output["facilities"].append({"osm_id": osm_id, "amenity": tags["amenity"], "name": tags.get("name", ""), "geometry": geom})

    for node in root.findall("node"):
        tags = {t.get("k"): t.get("v") for t in node.findall("tag")}
        if tags:
            add_facility("n" + node.get("id"), tags, Point(nodes[node.get("id")]))

    for way in root.findall("way"):
        tags = {t.get("k"): t.get("v") for t in way.findall("tag")}
        refs = [n.get("ref") for n in way.findall("nd")]
        coords = [nodes[r] for r in refs if r in nodes]
        if len(coords) < 2:
            continue
        line = LineString(coords)
        wid = "w" + way.get("id")
        if "highway" in tags:
            output["roads"].append({"osm_id": wid, "highway": tags["highway"], "bridge": tags.get("bridge", ""), "name": tags.get("name", ""), "node_refs": ",".join(refs), "geometry": line})
        if "waterway" in tags:
            output["waterways"].append({"osm_id": wid, "waterway": tags["waterway"], "name": tags.get("name", ""), "name_en": tags.get("name:en", ""), "geometry": line})
        area = Polygon(coords) if len(coords) >= 4 and coords[0] == coords[-1] else None
        if area is not None and area.is_valid and not area.is_empty:
            if "building" in tags:
                output["buildings"].append({"osm_id": wid, "building": tags["building"], "geometry": area})
            add_facility(wid, tags, area)
    frames = {}
    for category, records in output.items():
        frame = gpd.GeoDataFrame(records, geometry="geometry", crs="EPSG:4326") if records else gpd.GeoDataFrame({"geometry": []}, geometry="geometry", crs="EPSG:4326")
        frames[category] = frame
    return frames


def fetch(candidate: str, refresh: bool = False) -> dict[str, gpd.GeoDataFrame]:
    bbox = CANDIDATES[candidate]["bbox"]
    base = DATA / "osm" / candidate
    base.mkdir(parents=True, exist_ok=True)
    raw = base / "extract.osm"
    url = OSM_API + "?bbox=" + ",".join(map(str, bbox))
    source_path = base / "source.json"
    cached_url = None
    if source_path.exists():
        import json
        cached_url = json.loads(source_path.read_text(encoding="utf-8")).get("url")
    if refresh or not raw.exists() or cached_url != url:
        response = requests.get(url, timeout=120, headers={"User-Agent": "FloodTwin-research-prototype/0.1"})
        response.raise_for_status()
        raw.write_bytes(response.content)
        write_json(source_path, {"url": url, "downloaded_utc": now_utc(), "bytes": raw.stat().st_size, "license": "ODbL; © OpenStreetMap contributors"})
    frames = parse_osm(raw)
    for name, frame in frames.items():
        path = base / f"{name}.geojson"
        frame.to_file(path, driver="GeoJSON")
        print(f"{candidate} {name}: {len(frame)} features")
    return frames


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", choices=[*CANDIDATES, "all"], default="all")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    for key in CANDIDATES if args.candidate == "all" else [args.candidate]:
        fetch(key, args.refresh)


if __name__ == "__main__":
    main()
