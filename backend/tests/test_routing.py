"""Module 7 graph, policy, snapping, exposure and API tests."""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import networkx as nx
import pytest
from fastapi.testclient import TestClient
from pyproj import Transformer
from shapely.geometry import LineString, box

from backend.api.main import app
from backend.routing.exposure import classify_road_exposure
from backend.routing.graph import directions
from backend.routing.service import RoutingEngine, RoutingError, get_engine

ROOT = Path(__file__).resolve().parents[2]


def tiny_engine() -> RoutingEngine:
    graph = nx.MultiDiGraph()
    transform = Transformer.from_crs(32642, 4326, always_xy=True)
    coords = {"a": (770000, 3767000), "b": (770100, 3767000),
              "c": (770100, 3767100), "d": (770200, 3767000), "isolated": (772000, 3767000)}
    for node, (x, y) in coords.items():
        lon, lat = transform.transform(x, y)
        graph.add_node(node, x=x, y=y, lon=lon, lat=lat)
    for u, v, exposed, key in (("a", "b", 100, "wet"), ("b", "d", 0, "short"),
                               ("a", "c", 0, "dry1"), ("c", "d", 0, "dry2")):
        length = LineString([coords[u], coords[v]]).length
        graph.add_edge(u, v, key=key, length_m=length, time_min=length / 500,
                       exposed_m=exposed, near_m=0, unknown_m=0, osm_way_id="w" + key)
    return RoutingEngine(graph, {"test": True}, max_snap_m=150)


def test_oneway_and_directed_connectivity() -> None:
    assert directions({"oneway": "yes"}) == (True, False)
    assert directions({"oneway": "-1"}) == (False, True)
    assert directions({"junction": "roundabout"}) == (True, False)
    assert directions({}) == (True, True)
    engine = tiny_engine()
    assert engine.route_nodes("d", "a")["reachable"] is False
    assert engine.route_nodes("a", "isolated")["reachable"] is False
    assert engine.route_nodes("a", "d")["reachable"] is True


def test_policies_and_route_geojson() -> None:
    engine = tiny_engine()
    normal = engine.route_nodes("a", "d", "normal")
    cautious = engine.route_nodes("a", "d", "cautious", 10)
    conservative = engine.route_nodes("a", "d", "conservative")
    assert normal["potentially_exposed_km"] == .1
    assert cautious["potentially_exposed_km"] == 0
    assert conservative["potentially_exposed_km"] == 0
    assert cautious["distance_km"] > normal["distance_km"]
    assert normal["route_geojson"]["geometry"]["type"] == "LineString"
    assert len(normal["route_geojson"]["geometry"]["coordinates"]) == len(normal["node_ids"])
    assert engine.overlap_fraction(normal, cautious) < .8


def test_exposure_geometry_and_unknown() -> None:
    wet = box(0, 0, 10, 10)
    zones = (wet.buffer(.001), wet.buffer(30.001), box(0, 0, 100, 100), {})
    exposed = classify_road_exposure(LineString([(-10, 5), (20, 5)]), zones)
    assert exposed["exposure_class"] == "potentially_exposed"
    assert exposed["exposed_m"] == pytest.approx(10, abs=.01)
    unknown = classify_road_exposure(LineString([(200, 0), (210, 0)]), zones)
    assert unknown["exposure_class"] == "unknown" and unknown["unknown_m"] == pytest.approx(10)


def test_invalid_snap_empty_network_and_policy() -> None:
    engine = tiny_engine()
    with pytest.raises(RoutingError, match="Coordinates"):
        engine.snap([0])
    with pytest.raises(RoutingError, match="Invalid geographic"):
        engine.snap([181, 34])
    with pytest.raises(RoutingError, match="within"):
        engine.snap([0, 0])
    with pytest.raises(RoutingError, match="Policy"):
        engine.policy_graph("flying")
    with pytest.raises(RoutingError, match="penalty"):
        engine.policy_graph("cautious", 101)
    same = [engine.graph.nodes["a"]["lon"], engine.graph.nodes["a"]["lat"]]
    with pytest.raises(RoutingError, match="same road node"):
        engine.route(same, same)
    with pytest.raises(RoutingError, match="empty"):
        RoutingEngine(nx.MultiDiGraph(), {})


def test_actual_graph_routes_alternatives_and_api() -> None:
    engine = get_engine()
    assert engine.graph.number_of_nodes() == 7733
    assert engine.graph.number_of_edges() == 15882
    assert engine.metadata["weak_components"] > 1
    assert all(float(d["length_m"]) > 0 for _, _, d in engine.graph.edges(data=True))
    results = json.loads((ROOT / "results/module7/route_comparison.json").read_text())["pairs"]
    pair = results[0]
    origin, destination = pair["origin"]["coordinate"], pair["destination"]["coordinate"]
    compared = engine.compare(origin, destination)
    for policy in ("normal", "cautious", "conservative"):
        assert compared["routes"][policy]["distance_km"] == pair["policies"][policy]["distance_km"]
    alternatives = engine.alternatives(origin, destination)
    assert len(alternatives["routes"]) >= 2
    for first, second in zip(alternatives["routes"], alternatives["routes"][1:]):
        assert engine.overlap_fraction(first, second) <= .8
    client = TestClient(app)
    assert client.get("/routing/status").json()["status"] == "ready_exploratory"
    assert client.get("/routing/network").json()["node_count"] == 7733
    body = {"origin": origin, "destination": destination}
    assert client.post("/routing/route", json=body).status_code == 200
    assert client.post("/routing/compare", json=body).json()["routes"]["normal"]["reachable"]
    assert client.post("/routing/alternatives", json=body).status_code == 200
    assert client.post("/routing/route", json={**body, "travel_mode": "walking"}).status_code == 422
    assert client.post("/routing/route", json={**body, "origin": [0, 0]}).status_code == 422
    unreachable_pair = results[1]
    unavailable = client.post("/routing/route", json={"origin": unreachable_pair["origin"]["coordinate"],
        "destination": unreachable_pair["destination"]["coordinate"], "policy": "conservative"})
    assert unavailable.status_code == 409
    road = gpd.read_file(ROOT / "data/processed/module7/road_edges.geojson")
    assert road.crs.to_epsg() == 32642 and len(road) == engine.graph.number_of_edges()
