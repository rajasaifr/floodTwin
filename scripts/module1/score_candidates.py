"""Update candidate evidence and apply a declared five-part weighted score."""
from __future__ import annotations

import csv

from common import DATA, read_json, write_json

WEIGHTS = {"historical_flood": 0.30, "infrastructure": 0.25,
           "sfincs_feasibility": 0.25, "satellite_and_dem": 0.15,
           "visual_potential": 0.05}


def main() -> None:
    path = DATA / "candidate_metrics.csv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    dem = read_json(DATA / "dem_coverage.json")["candidates"]
    sar = read_json(DATA / "sentinel1_coverage.json")["candidates"]
    river = read_json(DATA / "river_data.json")
    for row in rows:
        key = row["candidate"]
        row["elevation_min_m"] = dem[key]["min_m"]
        row["elevation_max_m"] = dem[key]["max_m"]
        row["dem_coverage_pct"] = dem[key]["coverage_pct"]
        row["sentinel1_scenes"] = sar[key]["scene_count"]
        row["river_boundary_observation"] = "FFD daily observed discharge; no stage"
    def num(row, field):
        return float(row[field])
    peak_flood_max = max(max(num(r, "flood_20250816_km2"), num(r, "flood_20250820_km2")) for r in rows)
    flood20_max = max(num(r, "flood_20250820_km2") for r in rows)
    road_max = max(num(r, "road_length_km") for r in rows)
    junction_max = max(num(r, "road_intersections") for r in rows)
    facility_max = max(num(r, "hospitals") + num(r, "schools") for r in rows)
    bridge_max = max(num(r, "bridges") for r in rows)
    flooded_road_max = max(num(r, "flooded_road_km_20250816") for r in rows)
    for row in rows:
        facilities = num(row, "hospitals") + num(row, "schools")
        parts = {
            "historical_flood": 5 * (0.65 * max(num(row, "flood_20250816_km2"), num(row, "flood_20250820_km2")) / peak_flood_max + 0.35 * num(row, "flood_20250820_km2") / flood20_max),
            "infrastructure": 5 * (0.4 * num(row, "road_length_km") / road_max + 0.3 * num(row, "road_intersections") / junction_max + 0.2 * facilities / facility_max + 0.1 * num(row, "bridges") / bridge_max),
            # Common constraint: public DEM and discharge exist, but stage and a
            # hydraulically defensible computational domain remain unresolved.
            "sfincs_feasibility": 3.0 if num(row, "dem_coverage_pct") == 100 and row["osm_kabul_river_in_area"] == "True" and river["ffd_observations"]["count"] >= 1 else 0.0,
            "satellite_and_dem": 5.0 if num(row, "dem_coverage_pct") == 100 and num(row, "sentinel1_scenes") >= 2 else 0.0,
            "visual_potential": 5 * (0.7 * num(row, "flooded_road_km_20250816") / flooded_road_max + 0.3 * facilities / facility_max),
        }
        for label, value in parts.items():
            row[f"score_{label}_0_to_5"] = round(value, 3)
        row["weighted_score_0_to_5"] = round(sum(parts[k] * WEIGHTS[k] for k in WEIGHTS), 3)
        row["sfincs_suitability"] = "Conditional: larger domain, continuous discharge and downstream stage needed"
        row["ranking_confidence"] = "Moderate: OSM buildings sparse; DEM is DSM; only daily discharge, no stage"
    rows.sort(key=lambda row: -float(row["weighted_score_0_to_5"]))
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_json(DATA / "scoring_method.json", {
        "weights": WEIGHTS, "range": "0 to 5 for each component and total",
        "historical_flood": "5 × (0.65 × max(Aug16,Aug20) flood km² / candidate maximum + 0.35 × Aug20 flood km² / candidate maximum)",
        "infrastructure": "5 × (0.4 × road km / maximum + 0.3 × intersections / maximum + 0.2 × mapped hospitals+schools / maximum + 0.1 × bridges / maximum)",
        "sfincs_feasibility": "3 when DEM 100%, OSM river in window, and FFD observations exist; 0 otherwise. Stage and wider domain unresolved for all.",
        "satellite_and_dem": "5 when DEM 100% and at least two Sentinel-1 GRD scenes; 0 otherwise.",
        "visual_potential": "5 × (0.7 × Aug16 flooded road km / maximum + 0.3 × mapped hospitals+schools / maximum)",
        "building_exclusion": "OSM building mapping is too sparse to use as a reliable density signal.",
        "selection_note": "Scores rank candidate focus areas, not flood forecast skill or SFINCS readiness."})
    for row in rows:
        print(row["candidate"], row["weighted_score_0_to_5"])


if __name__ == "__main__":
    main()
