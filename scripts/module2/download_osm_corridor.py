"""Cache a small official OSM API extract around the provisional river corridor."""
from __future__ import annotations

import argparse
import hashlib
import xml.etree.ElementTree as ET

import requests

from common import OSM_CORRIDOR_BBOX, OSM_URL, RAW, now_utc, read_json, write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Refresh current OSM data")
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / "osm_corridor.osm"
    meta_path = RAW / "osm_corridor_source.json"
    url = OSM_URL + "?bbox=" + ",".join(map(str, OSM_CORRIDOR_BBOX))
    cached_url = read_json(meta_path).get("url") if meta_path.exists() else None
    if args.refresh or not path.exists() or cached_url != url:
        response = requests.get(url, timeout=120, headers={"User-Agent": "FloodTwin-research-prototype/0.2"})
        response.raise_for_status()
        if not response.content.startswith(b"<?xml"):
            raise ValueError("OSM API did not return expected XML")
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(response.content)
        ET.parse(temporary)
        temporary.replace(path)
        write_json(meta_path, {"url": url, "retrieved_utc": now_utc(), "bytes": path.stat().st_size,
                               "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                               "license": "Open Database License; © OpenStreetMap contributors",
                               "temporal_warning": "Current OSM, not an August 2025 snapshot"})
    root = ET.parse(path).getroot()
    print(f"OSM corridor: {len(root.findall('node'))} nodes, {len(root.findall('way'))} ways, {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
