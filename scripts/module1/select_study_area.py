"""Save the best eligible candidate as the verified Module 1 focus boundary."""
from __future__ import annotations

import argparse
import csv

import geopandas as gpd
from shapely.geometry import box, mapping

from common import CANDIDATES, DATA, PROJECTED_CRS, ROOT, now_utc, write_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", choices=list(CANDIDATES), help="Use a specific evaluated candidate")
    args = parser.parse_args()
    with (DATA / "candidate_metrics.csv").open(encoding="utf-8", newline="") as stream:
        rows = {row["candidate"]: row for row in csv.DictReader(stream)}
    if any("weighted_score_0_to_5" not in row for row in rows.values()):
        raise ValueError("Run score_candidates.py first")
    key = args.candidate or max(rows, key=lambda candidate: float(rows[candidate]["weighted_score_0_to_5"]))
    row = rows[key]
    if not (float(row["flood_20250820_km2"]) > 0 and float(row["flood_20250816_km2"]) > 0 and
            float(row["road_length_km"]) > 0 and float(row["dem_coverage_pct"]) == 100 and
            int(row["sentinel1_scenes"]) >= 2):
        raise ValueError(f"Candidate {key} lacks essential verified evidence")
    boundary = box(*CANDIDATES[key]["bbox"])
    area_km2 = gpd.GeoSeries([boundary], crs=4326).to_crs(PROJECTED_CRS).area.iloc[0] / 1e6
    write_json(ROOT / "data" / "study_area.geojson", {
        "type": "FeatureCollection", "name": "FloodTwin Nowshera dashboard focus area",
        "crs": {"type": "name", "properties": {"name": "EPSG:4326"}},
        "features": [{"type": "Feature", "properties": {"candidate": key, "name": row["name"],
                      "role": "dashboard_focus_area", "area_km2_epsg32642": round(area_km2, 4)},
                      "geometry": mapping(boundary)}]})
    write_json(ROOT / "data" / "study_area_metadata.json", {
        "area_name": row["name"], "candidate": key, "selected_utc": now_utc(),
        "bbox_epsg4326_west_south_east_north": CANDIDATES[key]["bbox"],
        "area_km2_epsg32642": round(area_km2, 4), "geojson_crs": "EPSG:4326",
        "analysis_crs": PROJECTED_CRS, "flood_event_dates": ["2025-08-16", "2025-08-20"],
        "unosat_product": "https://unosat.org/products/4175",
        "selection_score_0_to_5": float(row["weighted_score_0_to_5"]),
        "dataset_coverage": {"unosat_flood_polygons": "Verified both dates", "osm": "Current API extracts verified",
                             "copernicus_dem_glo30": "100% valid pixels in preview", "sentinel1": f"{row['sentinel1_scenes']} GRD scenes in 5–25 Aug 2025",
                             "ffd_river_discharge": "Daily 06:00 PST observations, 16–21 Aug 2025",
                             "river_water_level": "Unavailable"},
        "selection_reasons": ["Documented UNOSAT flood overlap on both dates", "Mapped road network, buildings and public facilities",
                              "Kabul River/floodplain, complete public DEM coverage and Sentinel-1 scene metadata"],
        "known_data_limitations": ["UNOSAT polygons preliminary and not field validated", "OSM features are incompletely mapped and current, not 2025 snapshot",
                                   "No observed water-level hydrograph or stage-discharge rating curve", "GLO-30 is a ~30 m DSM and misses channels and embankments",
                                   "This is a study focus area, not a verified SFINCS computational domain"],
        "sfincs_boundary_considerations": "Define a larger computational domain with surveyed/derived upstream inflow and downstream water-level boundaries; do not use this 5 km focus box as a solver boundary without sensitivity tests.",
        "metrics_file": "data/module1/candidate_metrics.csv"})
    print(f"Selected {key}: {row['name']} ({area_km2:.4f} km², score {row['weighted_score_0_to_5']}/5)")


if __name__ == "__main__":
    main()
