"""Controlled, cached candidate routing on the Module 7 OSM graph."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import networkx as nx
import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree

from backend.routing.graph import ROOT

POLICIES = {"normal", "cautious", "conservative"}
MAX_SNAP_M = 250.0
DEFAULT_PENALTY = 10.0


class RoutingError(Exception):
    def __init__(self, message: str, code: int = 422):
        super().__init__(message)
        self.code = code


def validate_coordinate(coordinate) -> tuple[float, float]:
    if not isinstance(coordinate, (list, tuple)) or len(coordinate) != 2:
        raise RoutingError("Coordinates must be [longitude, latitude]")
    try:
        lon, lat = float(coordinate[0]), float(coordinate[1])
    except (TypeError, ValueError) as exc:
        raise RoutingError("Coordinates must be numeric") from exc
    if not np.isfinite([lon, lat]).all() or not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise RoutingError("Invalid geographic coordinates")
    return lon, lat


class RoutingEngine:
    def __init__(self, graph: nx.MultiDiGraph, metadata: dict, max_snap_m: float = MAX_SNAP_M):
        if not graph.number_of_nodes() or not graph.number_of_edges():
            raise RoutingError("Road graph is empty", 503)
        self.graph = graph
        self.metadata = metadata
        self.max_snap_m = max_snap_m
        self.nodes = list(graph.nodes)
        self.tree = cKDTree(np.array([(graph.nodes[n]["x"], graph.nodes[n]["y"]) for n in self.nodes]))
        self.to_metric = Transformer.from_crs("EPSG:4326", "EPSG:32642", always_xy=True)
        self.to_geo = Transformer.from_crs("EPSG:32642", "EPSG:4326", always_xy=True)

    def snap(self, coordinate) -> dict:
        lon, lat = validate_coordinate(coordinate)
        x, y = self.to_metric.transform(lon, lat)
        distance, index = self.tree.query([x, y])
        if distance > self.max_snap_m:
            raise RoutingError(f"No mapped drivable road node within {self.max_snap_m:g} m (nearest {distance:.1f} m)")
        node = self.nodes[int(index)]
        return {"node_id": node, "distance_m": round(float(distance), 3), "requested_lonlat": [lon, lat],
                "snapped_lonlat": [self.graph.nodes[node]["lon"], self.graph.nodes[node]["lat"]]}

    def policy_graph(self, policy: str, penalty: float = DEFAULT_PENALTY) -> nx.DiGraph:
        if policy not in POLICIES:
            raise RoutingError("Policy must be normal, cautious or conservative")
        if not np.isfinite(penalty) or not 0 <= penalty <= 100:
            raise RoutingError("Exposure penalty must be between 0 and 100")
        directed = nx.DiGraph()
        directed.add_nodes_from(self.graph.nodes)
        for u, v, key, data in self.graph.edges(keys=True, data=True):
            if policy == "conservative" and float(data["exposed_m"]) > 1e-5:
                continue
            weight = float(data["length_m"])
            if policy == "cautious":
                weight += penalty * float(data["exposed_m"]) + min(2.0, penalty / 5) * float(data["near_m"])
            if not directed.has_edge(u, v) or weight < directed[u][v]["weight"]:
                directed.add_edge(u, v, weight=weight, edge_key=key,
                                  length_m=float(data["length_m"]), time_min=float(data["time_min"]),
                                  exposed_m=float(data["exposed_m"]), near_m=float(data["near_m"]),
                                  unknown_m=float(data["unknown_m"]), osm_way_id=data["osm_way_id"])
        return directed

    def route_nodes(self, source: str, target: str, policy: str = "normal",
                    penalty: float = DEFAULT_PENALTY, weighted_graph: nx.DiGraph | None = None) -> dict:
        graph = weighted_graph if weighted_graph is not None else self.policy_graph(policy, penalty)
        if source not in graph or target not in graph:
            raise RoutingError("Source or destination road node is absent")
        try:
            nodes = nx.shortest_path(graph, source, target, weight="weight")
        except nx.NetworkXNoPath:
            return {"reachable": False, "policy": policy, "reason": "No directed path under this routing policy",
                    "source_node": source, "destination_node": target}
        return self.describe_path(nodes, graph, policy)

    def describe_path(self, nodes: list[str], graph: nx.DiGraph, policy: str) -> dict:
        edges = [graph[u][v] for u, v in zip(nodes[:-1], nodes[1:])]
        points = [self.graph.nodes[n] for n in nodes]
        coordinates = [[float(point["lon"]), float(point["lat"])] for point in points]
        return {"reachable": True, "policy": policy, "source_node": nodes[0], "destination_node": nodes[-1],
                "node_ids": nodes, "edge_keys": [edge["edge_key"] for edge in edges],
                "osm_way_ids": [edge["osm_way_id"] for edge in edges],
                "route_geojson": {"type": "Feature", "geometry": {"type": "LineString", "coordinates": coordinates},
                                  "properties": {"policy": policy, "classification": "candidate_route_not_verified_safe"}},
                "distance_km": round(sum(edge["length_m"] for edge in edges) / 1000, 6),
                "estimated_time_min": round(sum(edge["time_min"] for edge in edges), 3),
                "potentially_exposed_km": round(sum(edge["exposed_m"] for edge in edges) / 1000, 6),
                "near_detected_water_km": round(sum(edge["near_m"] for edge in edges) / 1000, 6),
                "unknown_coverage_km": round(sum(edge["unknown_m"] for edge in edges) / 1000, 6),
                "warnings": ["Candidate only: satellite-model water is not a confirmed closure or safety assessment",
                             "Travel time uses assumed road-class speeds; no traffic, turns or dispatch delay",
                             "Graph is from current OSM, not an August 2025 snapshot"]}

    def route(self, origin, destination, policy: str = "normal", penalty: float = DEFAULT_PENALTY) -> dict:
        start, finish = self.snap(origin), self.snap(destination)
        if start["node_id"] == finish["node_id"]:
            raise RoutingError("Origin and destination snap to the same road node; choose more distinct locations")
        result = self.route_nodes(start["node_id"], finish["node_id"], policy, penalty)
        result["origin_snap"] = start
        result["destination_snap"] = finish
        return result

    def alternatives(self, origin, destination, policy: str = "cautious", penalty: float = DEFAULT_PENALTY,
                     limit: int = 3, max_overlap: float = .8) -> dict:
        if not 1 <= limit <= 3:
            raise RoutingError("Alternative limit must be 1–3")
        start, finish = self.snap(origin), self.snap(destination)
        if start["node_id"] == finish["node_id"]:
            raise RoutingError("Origin and destination snap to the same road node; choose more distinct locations")
        graph = self.policy_graph(policy, penalty)
        best = self.route_nodes(start["node_id"], finish["node_id"], policy, penalty, graph)
        if not best["reachable"]:
            return {"routes": [], "reachable": False, "reason": best["reason"]}
        routes = [best]
        # Iteratively penalize chosen edges to seek distinct candidates. Every
        # returned path is remeasured against unmodified policy costs.
        for attempt in range(1, 13):
            if len(routes) >= limit:
                break
            trial = graph.copy()
            for route in routes:
                for u, v in zip(route["node_ids"][:-1], route["node_ids"][1:]):
                    if trial.has_edge(u, v):
                        trial[u][v]["weight"] *= 1 + attempt * 2
            candidate = self.route_nodes(start["node_id"], finish["node_id"], policy, penalty, trial)
            if not candidate["reachable"] or candidate["node_ids"] == best["node_ids"]:
                continue
            candidate = self.describe_path(candidate["node_ids"], graph, policy)
            if candidate["distance_km"] > best["distance_km"] * 1.8:
                continue
            if all(self.overlap_fraction(candidate, existing) <= max_overlap for existing in routes):
                routes.append(candidate)
        return {"reachable": True, "routes": routes,
                "diversity_rule": "shared directed-edge length / shorter route length <= 0.80; candidate <= 1.8x shortest distance",
                "origin_snap": start, "destination_snap": finish,
                "note": "Fewer than three routes means no further sufficiently distinct candidate was found"}

    def overlap_fraction(self, first: dict, second: dict) -> float:
        first_edges = set(first["edge_keys"])
        second_edges = set(second["edge_keys"])
        shorter = min(first["distance_km"], second["distance_km"])
        if shorter <= 0:
            return 1.0
        shared = sum(float(data["length_m"]) for _, _, key, data in self.graph.edges(keys=True, data=True)
                     if key in first_edges & second_edges)
        return shared / (shorter * 1000)

    def compare(self, origin, destination, penalty: float = DEFAULT_PENALTY) -> dict:
        start, finish = self.snap(origin), self.snap(destination)
        if start["node_id"] == finish["node_id"]:
            raise RoutingError("Origin and destination snap to the same road node; choose more distinct locations")
        routes = {policy: self.route_nodes(start["node_id"], finish["node_id"], policy, penalty)
                  for policy in ("normal", "cautious", "conservative")}
        baseline = routes["normal"]
        for route in routes.values():
            if route["reachable"] and baseline["reachable"]:
                route["distance_change_km"] = round(route["distance_km"] - baseline["distance_km"], 6)
                route["changed_from_normal"] = route["edge_keys"] != baseline["edge_keys"]
        return {"classification": "candidate_routes_on_exploratory_satellite_model_exposure",
                "origin_snap": start, "destination_snap": finish, "penalty": penalty, "routes": routes}


@lru_cache(maxsize=1)
def get_engine(root: Path = ROOT) -> RoutingEngine:
    path = root / "data/processed/module7/road_graph.graphml"
    if not path.is_file():
        raise RoutingError("Build Module 7 network first", 503)
    graph = nx.read_graphml(path, force_multigraph=True)
    metadata = json.loads((path.parent / "network_metadata.json").read_text())
    return RoutingEngine(graph, metadata)


def find_normal_route(origin, destination) -> dict:
    return get_engine().route(origin, destination, "normal")


def find_flood_aware_route(origin, destination, policy: str = "cautious", penalty: float = DEFAULT_PENALTY) -> dict:
    return get_engine().route(origin, destination, policy, penalty)


def find_alternative_routes(origin, destination, policy: str = "cautious", limit: int = 3) -> dict:
    return get_engine().alternatives(origin, destination, policy, limit=limit)


def check_destination_reachability(origin, destination, policy: str = "conservative") -> dict:
    route = get_engine().route(origin, destination, policy)
    return {"reachable": route["reachable"], "policy": policy, "reason": route.get("reason")}


def compare_routes(origin, destination, penalty: float = DEFAULT_PENALTY) -> dict:
    return get_engine().compare(origin, destination, penalty)
