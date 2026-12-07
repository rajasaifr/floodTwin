"""Read-only validation of the cached directed road network and route outputs."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.routing.service import get_engine  # noqa: E402


def validate(root: Path = ROOT) -> dict:
    out = root / "data/processed/module7"
    metadata = json.loads((out / "network_metadata.json").read_text())
    source = root / metadata["source_file"]
    assert hashlib.sha256(source.read_bytes()).hexdigest() == metadata["source_sha256"]
    graph = nx.read_graphml(out / "road_graph.graphml", force_multigraph=True)
    assert graph.number_of_nodes() == metadata["node_count"]
    assert graph.number_of_edges() == metadata["directed_edge_count"]
    assert len(list(nx.weakly_connected_components(graph))) == metadata["weak_components"]
    assert all(float(data["length_m"]) > 0 for _, _, data in graph.edges(data=True))
    assert all(data["exposure_class"] in {"potentially_exposed", "near_detected_water",
                                            "no_detected_exposure", "unknown"}
               for _, _, data in graph.edges(data=True))
    unique = {key.rsplit(":", 1)[0]: float(data["length_m"])
              for _, _, key, data in graph.edges(keys=True, data=True)}
    assert abs(sum(unique.values()) / 1000 - metadata["unique_road_length_km"]) < 1e-5
    nodes = gpd.read_file(out / "road_nodes.geojson")
    edges = gpd.read_file(out / "road_edges.geojson")
    assert nodes.crs.to_epsg() == edges.crs.to_epsg() == 32642
    assert len(nodes) == graph.number_of_nodes() and len(edges) == graph.number_of_edges()
    assert nodes.geometry.is_valid.all() and edges.geometry.is_valid.all()
    module6 = gpd.read_file(root / "data/processed/module6/exposed_roads.geojson")
    exposed_ids = set(module6.loc[module6.exposure_class == "intersecting_detected_water", "osm_id"])
    graph_ids = {data["osm_way_id"] for _, _, data in graph.edges(data=True)
                 if data["exposure_class"] == "potentially_exposed"}
    assert exposed_ids & graph_ids, "No overlap between Module 6 and graph-exposed OSM ways"
    experiments = json.loads((out / "route_experiments.json").read_text())
    summary = json.loads((root / "results/module7/route_comparison.json").read_text())
    assert len(experiments["pairs"]) == len(summary["pairs"]) >= 3
    engine = get_engine(root)
    route_files = 0
    for pair in experiments["pairs"]:
        assert pair["comparison"]["origin_snap"]["distance_m"] <= metadata["max_endpoint_snap_m"]
        assert pair["comparison"]["destination_snap"]["distance_m"] <= metadata["max_endpoint_snap_m"]
        for policy, route in pair["comparison"]["routes"].items():
            if not route["reachable"]:
                continue
            assert all(graph.has_edge(u, v, key) for u, v, key in zip(
                route["node_ids"][:-1], route["node_ids"][1:], route["edge_keys"]))
            assert abs(route["distance_km"] - sum(float(graph[u][v][key]["length_m"])
                for u, v, key in zip(route["node_ids"][:-1], route["node_ids"][1:], route["edge_keys"])) / 1000) < 1e-5
            if policy == "conservative":
                assert route["potentially_exposed_km"] == 0
            feature = json.loads((out / "routes" / f"{pair['id']}_{policy}.geojson").read_text())
            assert feature["geometry"]["type"] == "LineString"
            assert len(feature["geometry"]["coordinates"]) == len(route["node_ids"])
            route_files += 1
    for name in ("road_network", "road_exposure", "normal_vs_cautious", "conservative_reachability", "route_comparison"):
        with Image.open(root / "results/module7/figures" / f"{name}.png") as image:
            image.verify()
    return {"status": "PASS", "nodes": graph.number_of_nodes(), "directed_edges": graph.number_of_edges(),
            "weak_components": metadata["weak_components"], "route_geojson_files_checked": route_files,
            "figures_checked": 5, "exposed_osm_way_overlap_with_module6": len(exposed_ids & graph_ids)}


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
