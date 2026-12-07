"""Create a provisional SFINCS corridor and map-derived river-edge candidates."""
from __future__ import annotations

import argparse

import geopandas as gpd
from shapely.geometry import LineString, box, mapping
from shapely.ops import unary_union

from common import GEOGRAPHIC_CRS, METRIC_CRS, OSM_CORRIDOR_BBOX, PROCESSED, RAW, focus_area, now_utc, write_json
from osm_reader import read_osm


def crossing(river, longitude: float, south: float, north: float):
    edge = LineString([(longitude, south), (longitude, north)])
    intersection = river.intersection(edge)
    if intersection.geom_type != "Point":
        raise ValueError(f"Kabul centerline does not have exactly one crossing at longitude {longitude}: {intersection}")
    return intersection


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    _, _, ways = read_osm(RAW / "osm_corridor.osm")
    kabul = [way["line"] for way in ways if way["tags"].get("name:en") == "Kabul River" and way["tags"].get("waterway") == "river"]
    if not kabul:
        raise ValueError("Named Kabul River centerline absent from OSM extract")
    river = unary_union(kabul)
    west, south, east, north = OSM_CORRIDOR_BBOX
    domain = box(*OSM_CORRIDOR_BBOX)
    focus = focus_area().geometry.iloc[0]
    if not domain.contains(focus):
        raise ValueError("Proposed domain must fully contain Module 1 focus area")
    upstream = crossing(river, west, south, north)
    downstream = crossing(river, east, south, north)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    write_json(PROCESSED / "proposed_computational_domain.geojson", {
        "type": "FeatureCollection", "name": "Provisional SFINCS computational domain", "crs": {"type": "name", "properties": {"name": GEOGRAPHIC_CRS}},
        "features": [{"type": "Feature", "properties": {"name": "Nowshera Kabul River corridor", "status": "provisional",
                       "purpose": "hydraulic feasibility screening only", "not_a_final_model_grid": True}, "geometry": mapping(domain)}]})
    features = []
    for role, point in (("possible_upstream_inflow", upstream), ("possible_downstream_water_level", downstream)):
        features.append({"type": "Feature", "properties": {"role": role, "status": "provisional_map_derived",
                         "is_gauge": False, "has_observed_hydrograph": False,
                         "note": "OSM centerline/domain-edge intersection; hydraulic suitability and flow direction require verification"},
                         "geometry": mapping(point)})
    write_json(PROCESSED / "provisional_boundary_candidates.geojson", {
        "type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": GEOGRAPHIC_CRS}}, "features": features})
    projected_domain = gpd.GeoSeries([domain], crs=GEOGRAPHIC_CRS).to_crs(METRIC_CRS).iloc[0]
    projected_focus = gpd.GeoSeries([focus], crs=GEOGRAPHIC_CRS).to_crs(METRIC_CRS).iloc[0]
    margins = {"west_m": projected_focus.bounds[0] - projected_domain.bounds[0],
               "south_m": projected_focus.bounds[1] - projected_domain.bounds[1],
               "east_m": projected_domain.bounds[2] - projected_focus.bounds[2],
               "north_m": projected_domain.bounds[3] - projected_focus.bounds[3]}
    metadata = {"created_utc": now_utc(), "status": "provisional", "bbox_epsg4326": OSM_CORRIDOR_BBOX,
                "area_km2_epsg32642": round(projected_domain.area / 1e6, 4),
                "focus_area_km2_epsg32642": round(projected_focus.area / 1e6, 4),
                "approximate_axis_margins": {key: round(value, 1) for key, value in margins.items()},
                "mapped_kabul_river_inside_km": None,
                "boundary_candidates_epsg4326": {"upstream_west": list(upstream.coords[0]),
                                                    "downstream_east": list(downstream.coords[0])},
                "source": "OpenStreetMap named Kabul River way and Module 1 focus area",
                "limitations": ["Rectangle is a screening candidate, not a hydraulically calibrated solver mask",
                                "OSM line is a mapped centerline, not surveyed channel or flow-direction proof",
                                "No stage time series or confirmed gauge datum at boundary crossings"]}
    clipped_river = gpd.GeoSeries([river.intersection(domain)], crs=GEOGRAPHIC_CRS).to_crs(METRIC_CRS)
    metadata["mapped_kabul_river_inside_km"] = round(clipped_river.length.iloc[0] / 1000, 3)
    write_json(PROCESSED / "domain_metadata.json", metadata)
    print(f"Provisional domain {metadata['area_km2_epsg32642']} km²; centerline crossings {upstream.wkt}, {downstream.wkt}")


if __name__ == "__main__":
    main()
