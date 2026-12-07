"""Small OSM XML reader preserving native IDs and tags for local extracts."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon


def read_osm(path: Path) -> tuple[dict[str, Point], list[dict], list[dict]]:
    root = ET.parse(path).getroot()
    nodes = {n.get("id"): Point(float(n.get("lon")), float(n.get("lat"))) for n in root.findall("node")}
    tagged_nodes = []
    for node in root.findall("node"):
        tags = {tag.get("k"): tag.get("v") for tag in node.findall("tag")}
        if tags:
            tagged_nodes.append({"osm_id": "n" + node.get("id"), "tags": tags, "geometry": nodes[node.get("id")]})
    ways = []
    for way in root.findall("way"):
        tags = {tag.get("k"): tag.get("v") for tag in way.findall("tag")}
        refs = [nd.get("ref") for nd in way.findall("nd")]
        coords = [nodes[ref].coords[0] for ref in refs if ref in nodes]
        if len(coords) < 2:
            continue
        line = LineString(coords)
        polygon = Polygon(coords) if len(coords) >= 4 and coords[0] == coords[-1] else None
        ways.append({"osm_id": "w" + way.get("id"), "tags": tags, "node_refs": refs,
                     "line": line, "polygon": polygon})
    return nodes, tagged_nodes, ways


def road_intersections(nodes: dict[str, Point], ways: list[dict], boundary) -> list[dict]:
    adjacent: dict[str, set[str]] = defaultdict(set)
    attached_ways: dict[str, set[str]] = defaultdict(set)
    for way in ways:
        if "highway" not in way["tags"]:
            continue
        refs = way["node_refs"]
        for ref in refs:
            attached_ways[ref].add(way["osm_id"])
        for first, second in zip(refs[:-1], refs[1:]):
            adjacent[first].add(second)
            adjacent[second].add(first)
    return [{"osm_id": "n" + ref, "degree": len(neighbors),
             "road_way_count": len(attached_ways[ref]), "geometry": nodes[ref]}
            for ref, neighbors in adjacent.items() if len(neighbors) >= 3 and ref in nodes and boundary.covers(nodes[ref])]
