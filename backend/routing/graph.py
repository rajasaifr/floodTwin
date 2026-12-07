"""Build a directed metric OSM road graph from the cached Nowshera extract."""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import geopandas as gpd
import networkx as nx
import osmnx as ox
from pyproj import Transformer
from shapely.geometry import LineString, Point

from backend.routing.exposure import classify_road_exposure, load_exposure_zones

ROOT = Path(__file__).resolve().parents[2]
CRS = "EPSG:32642"
DRIVABLE = {"trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link",
            "tertiary", "tertiary_link", "residential", "unclassified", "service", "living_street"}
SPEED_KMH = {"trunk": 50, "trunk_link": 30, "primary": 40, "primary_link": 25,
             "secondary": 35, "secondary_link": 25, "tertiary": 30, "tertiary_link": 20,
             "residential": 25, "unclassified": 25, "service": 15, "living_street": 10}


def _sha(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def directions(tags: dict) -> tuple[bool, bool]:
    """OSM forward/reverse permissions; turn restrictions are not modeled."""
    value = tags.get("oneway", "").lower()
    if value in {"yes", "true", "1"} or tags.get("junction") == "roundabout":
        return True, False
    if value in {"-1", "reverse"}:
        return False, True
    return True, True


def build_road_graph(root: Path = ROOT) -> tuple[nx.MultiDiGraph, dict]:
    source = root / "data/raw/module2/osm_corridor.osm"
    if not source.is_file():
        raise FileNotFoundError("Cached Module 2 OSM corridor extract is missing")
    # The existing reader retains OSM node IDs and each way's ordered node refs.
    sys.path.insert(0, str(root / "scripts/module2"))
    from osm_reader import read_osm  # noqa: E402
    nodes, _, ways = read_osm(source)
    transformer = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
    graph = nx.MultiDiGraph(crs=CRS, source="OSM corridor extract, retrieved 2026-10-19",
                            classification="exploratory_satellite_model_exposure")
    zones = load_exposure_zones(root / "data/processed/module5/flood_mask.tif")
    used_highway = Counter()
    skipped_refs = 0
    for way in ways:
        tags = way["tags"]
        highway = tags.get("highway")
        if highway not in DRIVABLE or tags.get("motor_vehicle") in {"no", "private"} or tags.get("access") in {"no", "private"}:
            continue
        forward, reverse = directions(tags)
        refs = way["node_refs"]
        used_highway[highway] += 1
        for ordinal, (a, b) in enumerate(zip(refs[:-1], refs[1:])):
            if a not in nodes or b not in nodes or a == b:
                skipped_refs += 1
                continue
            ax, ay = transformer.transform(nodes[a].x, nodes[a].y)
            bx, by = transformer.transform(nodes[b].x, nodes[b].y)
            geometry = LineString([(ax, ay), (bx, by)])
            length = geometry.length
            if length <= 0:
                continue
            for ref, x, y, lon, lat in ((a, ax, ay, nodes[a].x, nodes[a].y), (b, bx, by, nodes[b].x, nodes[b].y)):
                graph.add_node("n" + ref, x=x, y=y, lon=lon, lat=lat, osm_id="n" + ref)
            exposure = classify_road_exposure(geometry, zones)
            common = {"osm_way_id": way["osm_id"], "highway": highway, "name": tags.get("name", ""),
                      "bridge": tags.get("bridge", ""), "oneway": tags.get("oneway", ""),
                      "osm_tags_json": json.dumps(tags, ensure_ascii=False, sort_keys=True),
                      "length_m": length, "speed_kmh": SPEED_KMH[highway],
                      "time_min": length / (SPEED_KMH[highway] * 1000 / 60),
                      **exposure}
            if forward:
                graph.add_edge("n" + a, "n" + b, key=f"{way['osm_id']}:{ordinal}:f", **common)
            if reverse:
                graph.add_edge("n" + b, "n" + a, key=f"{way['osm_id']}:{ordinal}:r", **common)
    if not graph.number_of_edges():
        raise ValueError("No drivable OSM edges survived filtering")
    # OSMnx verifies that the OSM-node MultiDiGraph can be projected to
    # geospatial node/edge frames without inventing crossing connections.
    osm_nodes, osm_edges = ox.convert.graph_to_gdfs(graph)
    if len(osm_nodes) != graph.number_of_nodes() or len(osm_edges) != graph.number_of_edges():
        raise ValueError("OSMnx graph conversion lost nodes or edges")
    weak = list(nx.weakly_connected_components(graph))
    strong = list(nx.strongly_connected_components(graph))
    largest = max(weak, key=len)
    focus = gpd.read_file(root / "data/study_area.geojson").to_crs(CRS).geometry.union_all()
    focus_nodes = sum(focus.covers(Point(item["x"], item["y"])) for _, item in graph.nodes(data=True))
    unique_segments = {}
    for _, _, key, item in graph.edges(keys=True, data=True):
        unique_segments[key.rsplit(":", 1)[0]] = item["length_m"]
    metadata = {"module": 7, "crs": CRS, "source_file": "data/raw/module2/osm_corridor.osm",
                "source_sha256": _sha(source), "source_url": json.loads((root / "data/raw/module2/osm_corridor_source.json").read_text())["url"],
                "source_retrieved_utc": "2026-10-19T11:55:56+00:00",
                "node_count": graph.number_of_nodes(), "directed_edge_count": graph.number_of_edges(),
                "unique_road_length_km": round(sum(unique_segments.values()) / 1000, 6),
                "weak_components": len(weak), "strong_components": len(strong),
                "largest_weak_component_nodes": len(largest), "focus_nodes": focus_nodes,
                "highway_way_counts": dict(used_highway), "missing_way_node_pairs": skipped_refs,
                "exposure_source": "data/processed/module5/flood_mask.tif",
                "module6_reference": "data/processed/module6/road_segments.geojson",
                "near_distance_m": 30, "excluded_highway_types": "footway/path/steps/track and other non-driving classes",
                "speed_assumptions_kmh": SPEED_KMH, "max_endpoint_snap_m": 250,
                "warning": "Current OSM graph; no turn restrictions or verified closures; exposure is AI-model-derived"}
    return graph, metadata


def save_graph(graph: nx.MultiDiGraph, metadata: dict, root: Path = ROOT) -> None:
    out = root / "data/processed/module7"
    out.mkdir(parents=True, exist_ok=True)
    nx.write_graphml(graph, out / "road_graph.graphml")
    nodes = [{"osm_id": n, "x": data["x"], "y": data["y"], "geometry": Point(data["x"], data["y"])}
             for n, data in graph.nodes(data=True)]
    edges = []
    for u, v, key, data in graph.edges(keys=True, data=True):
        edges.append({"u": u, "v": v, "edge_key": key,
                      **{name: value for name, value in data.items() if isinstance(value, (str, int, float, bool))},
                      "geometry": LineString([(graph.nodes[u]["x"], graph.nodes[u]["y"]),
                                              (graph.nodes[v]["x"], graph.nodes[v]["y"])])})
    gpd.GeoDataFrame(nodes, geometry="geometry", crs=CRS).to_file(out / "road_nodes.geojson", driver="GeoJSON")
    gpd.GeoDataFrame(edges, geometry="geometry", crs=CRS).to_file(out / "road_edges.geojson", driver="GeoJSON")
    (out / "network_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
