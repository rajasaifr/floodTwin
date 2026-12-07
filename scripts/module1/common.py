"""Shared paths, coordinates, and source metadata for Module 1."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "module1"
RESULTS = ROOT / "results" / "module1"
UNOSAT = ROOT / "data" / "reference" / "unosat_4175"
PROJECTED_CRS = "EPSG:32642"
FLOOD_URL = "https://unosat.org/static/unosat_filesystem/4175/FL20250818PAK_SHP.zip"
FLOOD_DIR = UNOSAT / "FL20250818PAK_SHP"


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


# Search windows were derived from the clusters of UNOSAT flood polygons near
# Nowshera. Their exact bounds are reproducible, not surveyed project limits.
CANDIDATES = {
    "A": {"name": "Western Nowshera floodplain", "bbox": [71.823, 34.008, 71.877, 34.053]},
    "B": {"name": "Central Nowshera urban floodplain", "bbox": [71.925, 34.008, 71.979, 34.053]},
    "C": {"name": "Eastern Nowshera town and floodplain", "bbox": [71.938, 34.000, 71.992, 34.045]},
}
