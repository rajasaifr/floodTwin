"""Classify mapped infrastructure against Module 5 detected water pixels.

Intersections describe map geometry only; they imply neither damage nor passability.
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import shapes
from shapely import make_valid
from shapely.geometry import shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
CRS = "EPSG:32642"
SOURCE_CLASS = "exploratory_satellite_model_RTC_domain_shift"
NEAR_DISTANCE_M = 30.0


class ImpactError(Exception):
    """Required local data or geographic assumptions are invalid."""


def load_inventory(path: Path, focus, *, kind: str) -> gpd.GeoDataFrame:
    if not path.is_file():
        raise ImpactError(f"Missing infrastructure inventory: {path.name}")
    data = gpd.read_file(path)
    if data.crs is None:
        raise ImpactError(f"Missing CRS: {path.name}")
    if data["osm_id"].duplicated().any():
        raise ImpactError(f"Duplicate OSM IDs: {path.name}")
    if data.geometry.isna().any() or data.geometry.is_empty.any() or not data.geometry.is_valid.all():
        raise ImpactError(f"Invalid geometry: {path.name}")
    data = data.to_crs(CRS).copy()
    data.geometry = data.geometry.intersection(focus)
    data = data[~data.geometry.is_empty].copy()
    if kind == "road" and not data.geometry.geom_type.isin(["LineString", "MultiLineString"]).all():
        raise ImpactError("Road inventory contains non-line geometry")
    return data


def mask_polygons(mask_path: Path):
    """Return detected-water and valid-observation pixel footprints in the mask CRS."""
    with rasterio.open(mask_path) as source:
        if source.crs is None or source.crs.to_epsg() != 32642 or source.count != 1:
            raise ImpactError("Flood mask must be single-band EPSG:32642")
        values = source.read(1)
        valid = source.dataset_mask() > 0
        if not np.isin(values[valid], [0, 1]).all():
            raise ImpactError("Flood mask has values other than zero and one")
        wet = valid & (values == 1)
        water = unary_union([shape(geom) for geom, value in shapes(wet.astype("uint8"), mask=wet,
                                                                     transform=source.transform) if value == 1])
        footprint = unary_union([shape(geom) for geom, value in shapes(valid.astype("uint8"), mask=valid,
                                                                         transform=source.transform) if value == 1])
        return water, footprint, {"valid_pixels": int(valid.sum()), "detected_pixels": int(wet.sum()),
                                  "pixel_area_m2": abs(source.transform.a * source.transform.e),
                                  "crs": str(source.crs), "resolution_m": list(source.res)}


def classify(geometry, water, footprint, near_distance_m: float = NEAR_DISTANCE_M) -> str:
    """Separate direct geometry intersection, near exposure and unknown coverage."""
    if near_distance_m < 0:
        raise ValueError("Near distance must be nonnegative")
    if geometry.is_empty or not footprint.intersects(geometry):
        return "outside_observation"
    direct = geometry.intersection(water)
    if (direct.length > 0 if geometry.geom_type in ("LineString", "MultiLineString") else
            direct.area > 0 if geometry.geom_type in ("Polygon", "MultiPolygon") else
            water.intersects(geometry)):
        return "intersecting_detected_water"
    if not water.is_empty and geometry.distance(water) <= near_distance_m:
        return "near_detected_water"
    if not footprint.covers(geometry):
        return "partial_observation"
    return "outside_detected_water"


def split_road(geometry, water, footprint, near_distance_m: float = NEAR_DISTANCE_M) -> list[tuple[str, object]]:
    """Partition road geometry into disjoint classes, preserving exact line lengths."""
    # A centreline can lie exactly on a raster-pixel polygon edge. GEOS retains
    # that line in difference(polygon), so a 1 mm epsilon assigns it once.
    direct_zone = water.buffer(0.001)
    direct = geometry.intersection(direct_zone)
    remainder = geometry.difference(direct_zone)
    near_zone = water.buffer(near_distance_m + 0.001) if near_distance_m else direct_zone
    near = remainder.intersection(near_zone) if near_distance_m else remainder.difference(remainder)
    remainder = remainder.difference(near_zone)
    dry = remainder.intersection(footprint)
    unknown = remainder.difference(footprint)
    return [(label, part) for label, part in (
        ("intersecting_detected_water", direct), ("near_detected_water", near),
        ("outside_detected_water", dry), ("outside_observation", unknown))
        if not part.is_empty and part.length > 1e-7]


def _write(path: Path, records: list[dict]) -> None:
    frame = gpd.GeoDataFrame(records, geometry="geometry", crs=CRS) if records else gpd.GeoDataFrame(
        {"osm_id": [], "exposure_class": [], "geometry": []}, geometry="geometry", crs=CRS)
    frame.to_file(path, driver="GeoJSON")


def _record(row, category: str, exposure: str, geometry=None, **extra) -> dict:
    tags = getattr(row, "tags_json", None)
    return {"osm_id": row.osm_id, "category": category, "exposure_class": exposure,
            "source_classification": SOURCE_CLASS, "name": getattr(row, "name", None),
            "osm_tags_json": json.dumps(tags, ensure_ascii=False, sort_keys=True) if isinstance(tags, dict) else tags,
            "osm_source": "https://api.openstreetmap.org/api/0.6/map",
            "geometry": geometry if geometry is not None else row.geometry, **extra}


def analyze(root: Path = ROOT, near_distance_m: float = NEAR_DISTANCE_M) -> dict:
    if near_distance_m < 0 or near_distance_m > 1000:
        raise ValueError("Near distance must be between 0 and 1000 metres")
    focus_path = root / "data/study_area.geojson"
    focus_data = gpd.read_file(focus_path)
    if focus_data.crs is None or focus_data.empty:
        raise ImpactError("Study boundary is missing or has no CRS")
    focus = make_valid(focus_data.to_crs(CRS).geometry.union_all())
    source = root / "data/processed/module2"
    roads = load_inventory(source / "roads_epsg32642.geojson", focus, kind="road")
    buildings = load_inventory(source / "buildings_epsg32642.geojson", focus, kind="building")
    facilities = load_inventory(source / "critical_facilities_epsg32642.geojson", focus, kind="facility")
    bridges = load_inventory(source / "bridges_epsg32642.geojson", focus, kind="road")
    water, footprint, raster = mask_polygons(root / "data/processed/module5/flood_mask.tif")
    result_dir = root / "data/processed/module6"
    result_dir.mkdir(parents=True, exist_ok=True)
    segments, buildings_out, facilities_out, inventory = [], [], [], []
    for row in roads.itertuples():
        for idx, (exposure, part) in enumerate(split_road(row.geometry, water, footprint, near_distance_m)):
            segments.append(_record(row, "road", exposure, part, segment_id=f"{row.osm_id}:{idx}",
                                    highway=row.highway, bridge_tag=row.bridge,
                                    length_m=round(part.length, 3)))
    for data, category, destination in ((buildings, "building", buildings_out),
                                        (facilities, "facility", facilities_out)):
        for row in data.itertuples():
            exposure = classify(row.geometry, water, footprint, near_distance_m)
            extra = {"intersected_area_m2": round(row.geometry.intersection(water).area, 3)} if category == "building" else {"amenity": row.amenity}
            record = _record(row, category, exposure, **extra)
            destination.append(record)
            inventory.append(record)
    inventory.extend(segments)
    for row in bridges.itertuples():
        inventory.append(_record(row, "bridge_tagged_way", classify(row.geometry, water, footprint, near_distance_m),
                                 bridge_tag=row.bridge))
    # The source extract contains a city marker, not a mapped settlement boundary.
    from xml.etree import ElementTree
    from shapely.geometry import Point
    from pyproj import Transformer
    osm_path = root / "data/module1/osm/C/extract.osm"
    settlement_markers = []
    if osm_path.is_file():
        projection = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform
        for node in ElementTree.parse(osm_path).getroot().findall("node"):
            tags = {tag.get("k"): tag.get("v") for tag in node.findall("tag")}
            if tags.get("place") in {"city", "town", "village", "hamlet"}:
                marker = Point(*projection(float(node.get("lon")), float(node.get("lat"))))
                if focus.covers(marker):
                    settlement_markers.append({"osm_id": "n" + node.get("id"), "category": "settlement_marker",
                                               "name": tags.get("name"), "place": tags["place"],
                                               "exposure_class": classify(marker, water, footprint, near_distance_m),
                                               "source_classification": SOURCE_CLASS, "geometry": marker})
    inventory.extend(settlement_markers)
    exposed = {"intersecting_detected_water", "near_detected_water"}
    _write(result_dir / "road_segments.geojson", segments)
    _write(result_dir / "exposed_roads.geojson", [r for r in segments if r["exposure_class"] in exposed])
    _write(result_dir / "exposed_buildings.geojson", [r for r in buildings_out if r["exposure_class"] in exposed])
    _write(result_dir / "exposed_facilities.geojson", [r for r in facilities_out if r["exposure_class"] in exposed])
    _write(result_dir / "infrastructure_inventory.geojson", inventory)
    from collections import Counter
    road_lengths = {key: round(sum(r["length_m"] for r in segments if r["exposure_class"] == key) / 1000, 6)
                    for key in ("intersecting_detected_water", "near_detected_water", "outside_detected_water", "outside_observation")}
    summary = {"module": 6, "classification": SOURCE_CLASS, "crs": CRS,
               "near_distance_m": near_distance_m, "study_area_m2": round(focus.area, 1),
               "raster": raster, "detected_water_area_km2": round(raster["detected_pixels"] * raster["pixel_area_m2"] / 1e6, 6),
               "inventory": {"road_ways": len(roads), "road_segments": len(segments),
                             "mapped_buildings": len(buildings), "mapped_facilities": len(facilities),
                             "bridge_tagged_ways": len(bridges), "settlement_markers": len(settlement_markers)},
               "roads_length_km_by_class": road_lengths,
               "buildings_by_class": dict(Counter(r["exposure_class"] for r in buildings_out)),
               "facilities_by_class": dict(Counter(r["exposure_class"] for r in facilities_out)),
               "facilities_by_amenity_and_class": {amenity: dict(Counter(r["exposure_class"] for r in facilities_out if r["amenity"] == amenity))
                                                   for amenity in sorted({r["amenity"] for r in facilities_out})},
               "building_intersected_area_m2": round(sum(r["intersected_area_m2"] for r in buildings_out), 3),
               "source_paths": {"flood_mask": "data/processed/module5/flood_mask.tif",
                                "infrastructure": "data/processed/module2", "boundary": "data/study_area.geojson"},
               "osm_retrieved_utc": json.loads((source / "vector_processing.json").read_text())["sources"]["focus_osm"]["downloaded_utc"],
               "limitations": ["Predicted water is exploratory Radiance output with RTC domain shift; not confirmed damage or safe-road status",
                               "Detected water may include permanent river water, not event-only inundation",
                               "Current OSM is not an August 2025 snapshot and mapped buildings are incomplete",
                               "Settlement markers do not represent settlement footprints or populations",
                               "Road lines have no surveyed width/elevation; bridge-tagged geometry is not a hydraulic or passability survey",
                               "No SFINCS synthetic depths used in these impact totals"]}
    (result_dir / "impact_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def classify_depth(depth_m: float | None, valid: bool, threshold_m: float = 0.05) -> str:
    """Reusable depth classification for future calibrated runs; no synthetic data loaded."""
    if threshold_m <= 0:
        raise ValueError("Depth threshold must be positive")
    if not valid or depth_m is None or not np.isfinite(depth_m):
        return "unknown"
    return "depth_threshold_exceeded" if depth_m >= threshold_m else "below_depth_threshold"


def depth_exposure(geometry, depth_raster: Path, threshold_m: float = 0.05) -> dict:
    """Overlay one feature on a depth grid; caller must provide run classification.

    This is a reusable geometry calculation, never invoked for historical totals
    until a calibrated, appropriately labeled SFINCS raster is available.
    """
    if threshold_m <= 0:
        raise ValueError("Depth threshold must be positive")
    with rasterio.open(depth_raster) as source:
        if source.crs is None or source.crs.to_epsg() != 32642 or source.count != 1:
            raise ImpactError("Depth raster must be single-band EPSG:32642 in metres")
        if source.tags().get("units", "metres").lower() not in {"metres", "meters", "m"}:
            raise ImpactError("Depth raster units are not confirmed metres")
        depths = source.read(1)
        valid = (source.dataset_mask() > 0) & np.isfinite(depths)
        exceeded = valid & (depths >= threshold_m)
        wet = unary_union([shape(item) for item, value in shapes(exceeded.astype("uint8"), mask=exceeded,
                                                                   transform=source.transform) if value == 1])
        coverage = unary_union([shape(item) for item, value in shapes(valid.astype("uint8"), mask=valid,
                                                                        transform=source.transform) if value == 1])
        return {"exposure_class": classify(geometry, wet, coverage, 0).replace("intersecting_detected_water", "depth_threshold_exceeded")
                .replace("outside_detected_water", "below_depth_threshold"),
                "threshold_m": threshold_m, "intersected_area_m2": geometry.intersection(wet).area,
                "source_classification_required": True}


def read_summary(root: Path = ROOT) -> dict:
    path = root / "data/processed/module6/impact_summary.json"
    if not path.is_file():
        raise ImpactError("Module 6 analysis has not been generated")
    return json.loads(path.read_text(encoding="utf-8"))


def read_layer(name: str, root: Path = ROOT) -> dict:
    if name not in {"exposed_roads", "exposed_facilities", "road_segments"}:
        raise ImpactError("Unknown impact layer")
    path = root / "data/processed/module6" / f"{name}.geojson"
    if not path.is_file():
        raise ImpactError(f"Impact layer unavailable: {name}")
    return json.loads(path.read_text(encoding="utf-8"))
