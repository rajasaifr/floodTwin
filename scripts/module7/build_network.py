"""Build and cache a directed road graph from Module 2 OSM XML."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.routing.graph import build_road_graph, save_graph  # noqa: E402


if __name__ == "__main__":
    graph, metadata = build_road_graph()
    save_graph(graph, metadata)
    print(json.dumps(metadata, indent=2))
