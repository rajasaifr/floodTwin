"""Read small Copernicus GLO-30 COG windows without downloading whole tiles."""
from __future__ import annotations

import argparse
import csv
import math

import numpy as np
import rasterio
from rasterio.windows import from_bounds

from common import CANDIDATES, DATA, ROOT, now_utc, write_json

BASE = "https://copernicus-dem-30m.s3.amazonaws.com"


def tile_url(lat: int, lon: int) -> str:
    name = f"Copernicus_DSM_COG_10_N{lat:02d}_00_E{lon:03d}_00_DEM"
    return f"{BASE}/{name}/{name}.tif"


def tile_source(lat: int, lon: int) -> str:
    filename = tile_url(lat, lon).rsplit("/", 1)[-1]
    local = ROOT / "data" / "terrain" / "module1" / filename
    return str(local) if local.exists() and local.stat().st_size > 1_000_000 else tile_url(lat, lon)


def check(key: str) -> dict:
    bbox = CANDIDATES[key]["bbox"]
    arrays = []
    profiles = []
    for lon in range(math.floor(bbox[0]), math.ceil(bbox[2])):
        for lat in range(math.floor(bbox[1]), math.ceil(bbox[3])):
            url = tile_source(lat, lon)
            print(f"Opening DEM tile {url}", flush=True)
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_TIMEOUT="20", GDAL_HTTP_MAX_RETRY="1"):
                with rasterio.open(url) as src:
                    print(f"Opened {src.width} × {src.height} pixels", flush=True)
                    left, bottom = max(bbox[0], lon), max(bbox[1], lat)
                    right, top = min(bbox[2], lon + 1), min(bbox[3], lat + 1)
                    if left >= right or bottom >= top:
                        continue
                    win = from_bounds(left, bottom, right, top, src.transform).round_offsets().round_lengths()
                    data = src.read(1, window=win, masked=True)
                    print(f"Read {data.size} pixels", flush=True)
                    values = data.compressed()
                    arrays.append(values)
                    profiles.append({"url": url, "crs": str(src.crs), "resolution_deg": list(src.res),
                                     "pixels": int(data.size), "valid_pixels": int(values.size),
                                     "nodata": src.nodata})
    valid = np.concatenate(arrays) if arrays else np.array([])
    total = sum(x["pixels"] for x in profiles)
    if valid.size == 0:
        raise ValueError(f"No valid DEM pixels in candidate {key}")
    return {"candidate": key, "coverage_pct": round(100 * valid.size / total, 3),
            "min_m": round(float(valid.min()), 2), "max_m": round(float(valid.max()), 2),
            "tiles": profiles}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", choices=[*CANDIDATES, "all"], default="all")
    args = parser.parse_args()
    results = {}
    for key in CANDIDATES if args.candidate == "all" else [args.candidate]:
        results[key] = check(key)
        print(key, results[key]["coverage_pct"], results[key]["min_m"], results[key]["max_m"])
    output = DATA / "dem_coverage.json"
    if output.exists():
        import json
        prior = json.loads(output.read_text(encoding="utf-8"))
        results = {**prior.get("candidates", {}), **results}
    write_json(output, {"source": "https://registry.opendata.aws/copernicus-dem/",
                        "dataset": "Copernicus DEM GLO-30 Public COG (2021 release)",
                        "checked_utc": now_utc(), "candidates": results,
                        "limitations": "DSM, not bare-earth DTM; ~30 m cells cannot resolve channels, drains or embankments."})


if __name__ == "__main__":
    main()
