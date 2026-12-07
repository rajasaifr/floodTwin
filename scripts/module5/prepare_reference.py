"""Rasterize dated UNOSAT flood and water polygons without inventing dry pixels."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.satellite.evaluation import rasterize_positives  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "reference" / "unosat_4175" / "FL20250818PAK_SHP"
OUT = ROOT / "data" / "processed" / "module5"
SAR = ROOT / "data" / "raw" / "module5" / "sentinel1_flood.tif"


def clean_attribute(value):
    """Keep provenance JSON strict when source shapefile fields are NaN."""
    if value is None or bool(pd.isna(value)):
        return None
    return str(value)


def main() -> None:
    with rasterio.open(SAR) as source:
        profile = source.profile.copy()
        shape = source.shape
        transform = source.transform
        sar_valid = source.dataset_mask() > 0
        crs = source.crs
    focus = gpd.read_file(ROOT / "data" / "study_area.geojson").to_crs(crs)
    expected = {"flood": "S2_20250820_FloodExtent_PK.shp",
                "water": "S2_20250820_WaterExtent_PK.shp"}
    OUT.mkdir(parents=True, exist_ok=True)
    record = {"source": "https://unosat.org/products/4175", "sensor": "Sentinel-2",
              "reference_date": "2025-08-20", "optical_acquisition_utc": "2025-08-20T08:35:00Z",
              "radar_acquisition_utc": "2025-08-20T13:13:30Z",
              "temporal_offset_minutes_approx": 278.5,
              "crs": str(crs), "grid_shape": list(shape),
              "analysis_coverage_status": "No 20 August analysis-extent GIS layer in UNOSAT package",
              "evaluation_status": "BLOCKED: negative reference pixels and same-time flood state unverified",
              "layers": {}}
    for key, filename in expected.items():
        vectors = gpd.read_file(SOURCE / filename)
        if vectors.crs is None or len(vectors) == 0:
            raise RuntimeError(f"UNOSAT {filename} has no CRS or features")
        clipped = gpd.clip(vectors.to_crs(crs), focus)
        pixels = rasterize_positives(clipped.geometry, shape, transform)
        pixels[~sar_valid] = 255
        path = OUT / f"reference_{key}.tif"
        with rasterio.open(path, "w", **{**profile, "count": 1, "dtype": "uint8",
                                           "nodata": 255, "compress": "deflate", "tiled": True}) as destination:
            destination.write(pixels, 1)
            destination.write_mask((sar_valid * 255).astype("uint8"))
            destination.update_tags(reference="UNOSAT preliminary 2025-08-20",
                                    outside_polygon="unknown, not confirmed dry")
        record["layers"][key] = {"source_file": filename, "attributes": {name: clean_attribute(value) for name, value in vectors.drop(columns="geometry").iloc[0].items()},
                                  "local_file": str(path.relative_to(ROOT)).replace("\\", "/"),
                                  "positive_pixels": int(np.count_nonzero(pixels == 1)),
                                  "positive_area_m2": int(np.count_nonzero(pixels == 1) * 100)}
    # No verified negative coverage exists for this S2 layer. All pixels remain
    # excluded from formal accuracy scoring, including apparent dry background.
    evaluation = OUT / "evaluation_mask.tif"
    with rasterio.open(evaluation, "w", **{**profile, "count": 1, "dtype": "uint8",
                                             "nodata": 255, "compress": "deflate", "tiled": True}) as destination:
        destination.write(np.where(sar_valid, 0, 255).astype("uint8"), 1)
        destination.write_mask((sar_valid * 255).astype("uint8"))
        destination.update_tags(reason="No confirmed dry/reference coverage; formal metrics blocked")
    (OUT / "reference_metadata.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": record["evaluation_status"],
                      "flood_area_m2": record["layers"]["flood"]["positive_area_m2"],
                      "water_area_m2": record["layers"]["water"]["positive_area_m2"]}, indent=2))


if __name__ == "__main__":
    main()
