"""Repeatable real-OSM route comparisons; no closure observations are asserted."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.routing.service import get_engine  # noqa: E402


def location(facilities, osm_id: str) -> dict:
    selected = facilities[facilities.osm_id == osm_id]
    if len(selected) != 1:
        raise ValueError(f"Actual OSM facility not found: {osm_id}")
    row = selected.iloc[0]
    point = row.geometry.representative_point()
    return {"osm_id": osm_id, "name": row["name"] or row["amenity"], "type": row["amenity"],
            "coordinate": [point.x, point.y]}


def main() -> dict:
    engine = get_engine()
    facilities = gpd.read_file(ROOT / "data/processed/module2/critical_facilities_epsg32642.geojson").to_crs(4326)
    pairs = [
        {"id": "qazi_to_dhq", "origin": location(facilities, "n11434275884"),
         "destination": location(facilities, "n4273483395")},
        {"id": "cmh_to_city_marker", "origin": location(facilities, "w319129156"),
         "destination": {"osm_id": "n90536341", "name": "Nowshera", "type": "city_marker_not_settlement_footprint",
                         "coordinate": [71.981283, 34.0155606]}},
        {"id": "hospital_to_police", "origin": location(facilities, "n8280575221"),
         "destination": location(facilities, "n4142371391")},
    ]
    output = ROOT / "data/processed/module7"
    route_dir = output / "routes"
    route_dir.mkdir(parents=True, exist_ok=True)
    comparison = []
    for pair in pairs:
        result = engine.compare(pair["origin"]["coordinate"], pair["destination"]["coordinate"])
        pair["comparison"] = result
        summary = {"id": pair["id"], "origin": pair["origin"], "destination": pair["destination"],
                   "origin_snap_m": result["origin_snap"]["distance_m"],
                   "destination_snap_m": result["destination_snap"]["distance_m"], "policies": {}}
        for policy, route in result["routes"].items():
            summary["policies"][policy] = {key: route.get(key) for key in (
                "reachable", "distance_km", "estimated_time_min", "potentially_exposed_km",
                "near_detected_water_km", "unknown_coverage_km", "distance_change_km", "changed_from_normal", "reason")}
            if route["reachable"]:
                feature = dict(route["route_geojson"])
                feature["properties"].update({"pair_id": pair["id"], "origin_osm_id": pair["origin"]["osm_id"],
                                              "destination_osm_id": pair["destination"]["osm_id"],
                                              "distance_km": route["distance_km"],
                                              "potentially_exposed_km": route["potentially_exposed_km"]})
                (route_dir / f"{pair['id']}_{policy}.geojson").write_text(json.dumps(feature, ensure_ascii=False) + "\n", encoding="utf-8")
        comparison.append(summary)
    pairs[0]["alternatives"] = engine.alternatives(pairs[0]["origin"]["coordinate"],
                                                    pairs[0]["destination"]["coordinate"], "cautious", limit=3)
    (output / "route_experiments.json").write_text(json.dumps({"classification": "real_OSM_exploratory_satellite_model",
        "speed_assumptions_kmh": engine.metadata.get("speed_assumptions_kmh", "See backend/routing/graph.py"),
        "warning": "Candidate routes only; no observed road closures or verified passability", "pairs": pairs},
        ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result_out = ROOT / "results/module7"
    result_out.mkdir(parents=True, exist_ok=True)
    (result_out / "route_comparison.json").write_text(json.dumps({"classification": "candidate_routes_not_verified_safe",
        "pairs": comparison}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(comparison, ensure_ascii=False, indent=2))
    return {"pairs": comparison}


if __name__ == "__main__":
    main()
