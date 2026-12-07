"""Query ASF public Sentinel-1 scene metadata around the August 2025 flood."""
from __future__ import annotations

import argparse

import requests

from common import CANDIDATES, DATA, now_utc, write_json

API = "https://api.daac.asf.alaska.edu/services/search/param"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2025-08-05T00:00:00Z")
    parser.add_argument("--end", default="2025-08-25T00:00:00Z")
    args = parser.parse_args()
    results = {}
    for key, candidate in CANDIDATES.items():
        params = {"platform": "Sentinel-1", "processingLevel": "GRD_HD", "start": args.start,
                  "end": args.end, "bbox": ",".join(map(str, candidate["bbox"])), "output": "json"}
        response = requests.get(API, params=params, timeout=60)
        response.raise_for_status()
        payload = response.json()
        scenes = payload[0] if payload and isinstance(payload[0], list) else payload
        entries = []
        for scene in scenes:
            entries.append({k: scene.get(k) for k in ("granuleName", "sceneId", "startTime", "stopTime", "flightDirection", "polarization", "processingLevel", "beamMode", "absoluteOrbit", "centerLat", "centerLon", "stringFootprint")})
        results[key] = {"query_url": response.url, "scene_count": len(entries), "scenes": entries}
        print(key, len(entries), "scenes")
    write_json(DATA / "sentinel1_coverage.json", {"source": "ASF DAAC Sentinel-1 search metadata",
               "catalog": "https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S1_GRD",
               "checked_utc": now_utc(), "start": args.start, "end": args.end, "candidates": results,
               "note": "Search metadata only; no SAR raster downloaded or flood inference performed."})


if __name__ == "__main__":
    main()
