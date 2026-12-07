"""Cache required GLO-30 tile windows, mosaic, reproject and derive terrain maps."""
from __future__ import annotations

import argparse
import hashlib
import math

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.merge import merge
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from rasterio.windows import from_bounds
from scipy.ndimage import binary_erosion

from common import GEOGRAPHIC_CRS, METRIC_CRS, PROCESSED, RAW, dem_tile_url, now_utc, read_json, write_json

NODATA = -9999.0
RESOLUTION_M = 30.0
SOURCE_PADDING_DEG = 2 / 3600  # two GLO-30 source cells around the domain


def save_raster(path, data: np.ndarray, transform, crs, *, source: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    profile = {"driver": "GTiff", "height": data.shape[0], "width": data.shape[1], "count": 1,
               "dtype": "float32", "crs": crs, "transform": transform, "nodata": NODATA,
               "compress": "deflate", "predictor": 3, "tiled": True,
               "blockxsize": 256, "blockysize": 256}
    temporary = path.with_suffix(".part.tif")
    with rasterio.open(temporary, "w", **profile) as dst:
        dst.write(data.astype("float32"), 1)
        dst.update_tags(source=source, module="FloodTwin Module 2")
    temporary.replace(path)


def source_windows(bbox: list[float], refresh: bool) -> list[dict]:
    source_dir = RAW / "copernicus_dem"
    source_dir.mkdir(parents=True, exist_ok=True)
    records = []
    west, south, east, north = bbox
    for lon in range(math.floor(west), math.ceil(east)):
        for lat in range(math.floor(south), math.ceil(north)):
            bounds = (max(west - SOURCE_PADDING_DEG, lon), max(south - SOURCE_PADDING_DEG, lat),
                      min(east + SOURCE_PADDING_DEG, lon + 1), min(north + SOURCE_PADDING_DEG, lat + 1))
            if bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
                continue
            url = dem_tile_url(lat, lon)
            path = source_dir / f"glo30_2021_N{lat:02d}_E{lon:03d}_domain_window.tif"
            if refresh or not path.exists():
                print(f"Reading public GLO-30 COG window: {url}", flush=True)
                with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                                  GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MAX_RETRY="2"):
                    with rasterio.open(url) as src:
                        if str(src.crs) != GEOGRAPHIC_CRS:
                            raise ValueError(f"Unexpected DEM source CRS: {src.crs}")
                        window = from_bounds(*bounds, transform=src.transform).round_offsets().round_lengths()
                        data = src.read(1, window=window, masked=True)
                        if data.count() == 0:
                            raise ValueError(f"No valid DEM cells in {url} for {bounds}")
                        save_raster(path, data.filled(NODATA), src.window_transform(window), src.crs, source=url)
                print(f"Saved {path.name}", flush=True)
            with rasterio.open(path) as src:
                valid = src.read(1, masked=True)
                if str(src.crs) != GEOGRAPHIC_CRS or valid.count() == 0:
                    raise ValueError(f"Cached DEM window invalid: {path}")
                records.append({"tile_url": url, "local_window": str(path.relative_to(RAW.parent.parent.parent)).replace("\\", "/"),
                                "source_release": "Copernicus DEM GLO-30 Public COG, 2021 release",
                                "window_bounds_epsg4326": [round(value, 8) for value in src.bounds],
                                "resolution_degrees": list(src.res), "pixels": int(valid.size),
                                "valid_pixels": int(valid.count()),
                                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    return records


def terrain_derivatives(elevation: np.ndarray, inside: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    valid = inside & np.isfinite(elevation) & (elevation != NODATA)
    safe = np.where(valid, elevation, 0.0)
    north_gradient, east_gradient = np.gradient(safe, RESOLUTION_M, RESOLUTION_M)
    interior = binary_erosion(valid, structure=np.ones((3, 3), dtype=bool), border_value=0)
    slope = np.full(elevation.shape, NODATA, dtype="float32")
    slope[interior] = np.degrees(np.arctan(np.hypot(east_gradient[interior], north_gradient[interior])))
    # Illuminate from 315° azimuth and 45° above the horizon. This is a
    # visualization, not a hydraulic variable.
    aspect = np.arctan2(north_gradient, -east_gradient)
    azimuth = np.deg2rad(315.0)
    zenith = np.deg2rad(45.0)
    slope_rad = np.arctan(np.hypot(east_gradient, north_gradient))
    shade = 255 * (np.cos(zenith) * np.cos(slope_rad) + np.sin(zenith) * np.sin(slope_rad) * np.cos(azimuth - aspect))
    hillshade = np.full(elevation.shape, NODATA, dtype="float32")
    hillshade[interior] = np.clip(shade[interior], 0, 255)
    return slope, hillshade, interior


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Reread remote source COG windows")
    args = parser.parse_args()
    domain = gpd.read_file(PROCESSED / "proposed_computational_domain.geojson")
    if str(domain.crs) != GEOGRAPHIC_CRS or len(domain) != 1:
        raise ValueError("Proposed domain must be one EPSG:4326 polygon")
    bounds = list(domain.total_bounds)
    records = source_windows(bounds, args.refresh)
    source_paths = [RAW.parent.parent.parent / item["local_window"] for item in records]
    sources = [rasterio.open(path) for path in source_paths]
    try:
        mosaic_bounds = (bounds[0] - SOURCE_PADDING_DEG, bounds[1] - SOURCE_PADDING_DEG,
                         bounds[2] + SOURCE_PADDING_DEG, bounds[3] + SOURCE_PADDING_DEG)
        mosaic, source_transform = merge(sources, bounds=mosaic_bounds, nodata=NODATA, method="first")
    finally:
        for source in sources:
            source.close()
    if mosaic.shape[0] != 1:
        raise ValueError("Expected one DEM elevation band")
    save_raster(PROCESSED / "dem_mosaic_epsg4326.tif", mosaic[0], source_transform, GEOGRAPHIC_CRS,
                source="Mosaic of public Copernicus DEM GLO-30 2021 COG tile windows")

    metric_domain = domain.to_crs(METRIC_CRS).geometry.iloc[0]
    minx, miny, maxx, maxy = metric_domain.bounds
    origin_x = math.floor(minx / RESOLUTION_M) * RESOLUTION_M
    origin_y = math.ceil(maxy / RESOLUTION_M) * RESOLUTION_M
    width = math.ceil((maxx - origin_x) / RESOLUTION_M)
    height = math.ceil((origin_y - miny) / RESOLUTION_M)
    target_transform = from_origin(origin_x, origin_y, RESOLUTION_M, RESOLUTION_M)
    target = np.full((height, width), NODATA, dtype="float32")
    reproject(source=mosaic[0], destination=target, src_transform=source_transform, src_crs=GEOGRAPHIC_CRS,
              src_nodata=NODATA, dst_transform=target_transform, dst_crs=METRIC_CRS, dst_nodata=NODATA,
              resampling=Resampling.bilinear)
    inside = geometry_mask([metric_domain], out_shape=target.shape, transform=target_transform, invert=True)
    target[~inside] = NODATA
    valid = inside & np.isfinite(target) & (target != NODATA)
    coverage = 100 * valid.sum() / inside.sum()
    if coverage < 99.9:
        raise ValueError(f"DEM gap inside proposed domain: coverage {coverage:.3f}%")
    values = target[valid]
    if values.min() < 0 or values.max() > 8000:
        raise ValueError(f"Implausible local DEM elevation range: {values.min()}–{values.max()} m")
    save_raster(PROCESSED / "elevation_epsg32642_30m.tif", target, target_transform, METRIC_CRS,
                source="Copernicus DEM GLO-30 Public COG 2021; DSM, EGM2008 heights")
    slope, hillshade, derivative_valid = terrain_derivatives(target, inside)
    save_raster(PROCESSED / "slope_degrees_epsg32642_30m.tif", slope, target_transform, METRIC_CRS,
                source="Gradient of FloodTwin Module 2 GLO-30 DSM, 30 m")
    save_raster(PROCESSED / "hillshade_epsg32642_30m.tif", hillshade, target_transform, METRIC_CRS,
                source="315-degree azimuth, 45-degree sun altitude from GLO-30 DSM")
    metadata = {"processed_utc": now_utc(), "source_catalog": "https://registry.opendata.aws/copernicus-dem/",
                "source_product": "Copernicus DEM GLO-30 Public COG, 2021 release",
                "requested_2024_release_status": "Not downloaded: Copernicus Data Space requires a registered account/token for native 2024_1 products",
                "source_kind": "digital surface model", "vertical_datum": "EGM2008 geoid heights per product documentation",
                "source_crs": GEOGRAPHIC_CRS, "target_crs": METRIC_CRS, "target_resolution_m": RESOLUTION_M,
                "resampling": "bilinear", "source_tile_windows": records,
                "target_size_pixels": [width, height], "inside_domain_pixels": int(inside.sum()),
                "valid_inside_domain_pixels": int(valid.sum()), "coverage_inside_domain_pct": round(float(coverage), 5),
                "elevation_min_m": round(float(values.min()), 3), "elevation_max_m": round(float(values.max()), 3),
                "elevation_p01_m": round(float(np.percentile(values, 1)), 3),
                "elevation_p99_m": round(float(np.percentile(values, 99)), 3),
                "slope_valid_pixels": int(derivative_valid.sum()),
                "limitations": ["DSM is not a bare-earth terrain model", "No measured riverbed or embankment correction",
                                "Bilinear reprojection changes individual pixel values", "Slope/hillshade are descriptive only"]}
    write_json(PROCESSED / "dem_processing.json", metadata)
    print(f"DEM: {width}×{height} at 30 m, {coverage:.3f}% domain coverage, {values.min():.2f}–{values.max():.2f} m")


if __name__ == "__main__":
    main()
