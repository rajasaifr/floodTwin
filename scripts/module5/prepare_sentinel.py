"""Cache real pre/post Sentinel-1 RTC windows for the unchanged Nowshera focus.

Source is the public Microsoft Planetary Computer Sentinel-1 RTC STAC collection.
RTC gamma-nought is linear; output bands are 10*log10(linear gamma-nought).
This differs from the Earth Engine sigma-nought training product and is recorded.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "raw" / "module5"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
SAS = "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel-1-rtc"
DATES = {"preflood": ("2025-08-08", "2025-08-09"),
         "flood": ("2025-08-20", "2025-08-21")}


def get_item(day: str, next_day: str, bbox: list[float]) -> dict:
    response = requests.get(STAC + "/search", params={"collections": "sentinel-1-rtc",
        "bbox": ",".join(map(str, bbox)), "datetime": f"{day}T00:00:00Z/{next_day}T00:00:00Z",
        "limit": 20}, timeout=60)
    response.raise_for_status()
    candidates = [feature for feature in response.json().get("features", [])
                  if feature["properties"].get("sat:orbit_state") == "ascending"
                  and feature["properties"].get("sat:relative_orbit") == 173
                  and feature["properties"].get("sar:instrument_mode") == "IW"
                  and set(feature["properties"].get("sar:polarizations", [])) >= {"VV", "VH"}
                  and feature["properties"]["datetime"].startswith(day)]
    if len(candidates) != 1:
        raise RuntimeError(f"Expected one ascending orbit-173 VV/VH scene on {day}, got {len(candidates)}")
    return candidates[0]


def main() -> None:
    focus = gpd.read_file(ROOT / "data" / "study_area.geojson")
    if len(focus) != 1 or focus.crs.to_epsg() != 4326:
        raise RuntimeError("Original Module 1 study polygon is missing or has changed CRS")
    bbox = list(map(float, focus.total_bounds))
    projected = focus.to_crs(32642)
    left, bottom, right, top = projected.total_bounds
    left, bottom = math.floor(left / 10) * 10, math.floor(bottom / 10) * 10
    right, top = math.ceil(right / 10) * 10, math.ceil(top / 10) * 10
    width, height = int((right - left) / 10), int((top - bottom) / 10)
    transform = from_origin(left, top, 10, 10)
    inside = geometry_mask(projected.geometry, out_shape=(height, width), transform=transform,
                           invert=True, all_touched=False)
    OUT.mkdir(parents=True, exist_ok=True)
    token_response = requests.get(SAS, timeout=30)
    token_response.raise_for_status()
    # Never store the short-lived signed token in provenance or logs.
    token = token_response.json()["token"]
    manifest = {"checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "source": STAC + "/collections/sentinel-1-rtc", "study_boundary": "data/study_area.geojson",
                "output_crs": "EPSG:32642", "resolution_m": 10, "shape": [height, width],
                "band_order": ["VV", "VH"], "units": "dB = 10*log10(linear RTC gamma0)",
                "training_domain_warning": "RTC gamma0 differs from Earth Engine GRD sigma0 dB used for training",
                "scenes": {}}
    for label, (day, next_day) in DATES.items():
        output = OUT / f"sentinel1_{label}.tif"
        item = get_item(day, next_day, bbox)
        props = item["properties"]
        if output.is_file():
            with rasterio.open(output) as cached:
                if cached.count != 2 or cached.crs.to_epsg() != 32642 or cached.shape != (height, width):
                    raise RuntimeError(f"Cached raster has wrong grid: {output}")
                values = cached.read()
                valid = cached.dataset_mask() > 0
            print(f"REUSE {label}: {output}", flush=True)
        else:
            bands = []
            valid = inside.copy()
            for polarization in ("vv", "vh"):
                url = item["assets"][polarization]["href"] + "?" + token
                with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="3"):
                    with rasterio.open(url) as source:
                        if source.crs.to_epsg() != 32642:
                            raise RuntimeError("Expected EPSG:32642 RTC asset")
                        with WarpedVRT(source, crs="EPSG:32642", transform=transform,
                                       width=width, height=height,
                                       resampling=Resampling.bilinear, nodata=-32768) as aligned:
                            linear = aligned.read(1)
                good = np.isfinite(linear) & (linear > 0) & (linear != -32768)
                valid &= good
                db = np.full(linear.shape, -9999, dtype="float32")
                db[good] = 10 * np.log10(linear[good])
                bands.append(db)
                print(f"READ {label} {polarization.upper()} valid={int(good.sum())}", flush=True)
            profile = {"driver": "GTiff", "height": height, "width": width, "count": 2,
                       "dtype": "float32", "crs": "EPSG:32642", "transform": transform,
                       "nodata": -9999.0, "compress": "deflate", "tiled": True}
            with rasterio.open(output, "w", **profile) as destination:
                for index, band in enumerate(bands, 1):
                    destination.write(np.where(valid, band, -9999).astype("float32"), index)
                    destination.set_band_description(index, ("VV", "VH")[index - 1])
                destination.write_mask((valid * 255).astype("uint8"))
                destination.update_tags(source_product="Sentinel-1 RTC gamma0",
                                        acquisition_utc=props["datetime"],
                                        conversion="10*log10(linear gamma0)")
            values = np.stack(bands)
        manifest["scenes"][label] = {"stac_item_id": item["id"],
            "stac_item_url": STAC + "/collections/sentinel-1-rtc/items/" + item["id"],
            "acquisition_utc": props["datetime"], "start_utc": props.get("start_datetime"),
            "end_utc": props.get("end_datetime"), "instrument_mode": props.get("sar:instrument_mode"),
            "polarizations": props.get("sar:polarizations"), "orbit_direction": props.get("sat:orbit_state"),
            "relative_orbit": props.get("sat:relative_orbit"), "absolute_orbit": props.get("sat:absolute_orbit"),
            "asset_urls_without_tokens": {p: item["assets"][p]["href"] for p in ("vv", "vh")},
            "local_file": str(output.relative_to(ROOT)).replace("\\", "/"),
            "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "valid_focus_pixels": int(valid.sum()), "focus_pixels": int(inside.sum()),
            "band_min_max_db": [[float(np.min(band[valid])), float(np.max(band[valid]))]
                                for band in values]}
    (OUT / "sentinel1_metadata.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({label: {k: v for k, v in scene.items() if k in ("stac_item_id", "acquisition_utc", "valid_focus_pixels")}
                      for label, scene in manifest["scenes"].items()}, indent=2), flush=True)


if __name__ == "__main__":
    main()
