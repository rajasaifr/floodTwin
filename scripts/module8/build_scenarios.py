"""Create three explicitly hypothetical plans anchored to actual OSM locations."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from xml.etree import ElementTree

import geopandas as gpd
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.optimization.models import Scenario  # noqa: E402


def build() -> dict:
    source = ROOT / "data/processed/module2/critical_facilities_epsg32642.geojson"
    facilities = gpd.read_file(source).to_crs(4326)
    ids = {"n11434275884", "w319127713", "n8280575221", "n4273483395",
           "w319202593", "w319129156", "n4142371391"}
    locations = []
    for osm_id in sorted(ids):
        selected = facilities[facilities.osm_id == osm_id]
        if len(selected) != 1:
            raise ValueError(f"Expected one real mapped facility {osm_id}")
        row = selected.iloc[0]
        point = row.geometry.representative_point()
        locations.append({"osm_id": osm_id, "name": row["name"] or row["amenity"],
                          "kind": row["amenity"], "coordinate": [point.x, point.y]})
    xml = ROOT / "data/module1/osm/C/extract.osm"
    marker = next((node for node in ElementTree.parse(xml).getroot().findall("node")
                   if node.get("id") == "90536341"), None)
    if marker is None or not any(t.get("k") == "place" and t.get("v") == "city" for t in marker.findall("tag")):
        raise ValueError("Mapped Nowshera city marker is unavailable")
    locations.append({"osm_id": "n90536341", "name": "Nowshera city marker", "kind": "city_marker_not_boundary",
                      "coordinate": [float(marker.get("lon")), float(marker.get("lat"))]})
    base_teams = [
        {"id": "team_med_qazi", "start_location_id": "n11434275884", "capacity_units": 2,
         "capabilities": ["medical"], "available": True},
        {"id": "team_general_police", "start_location_id": "w319127713", "capacity_units": 2,
         "capabilities": ["general"], "available": True},
        {"id": "team_multi_hospital", "start_location_id": "n8280575221", "capacity_units": 1,
         "capabilities": ["medical", "general"], "available": True},
    ]
    destinations = [
        {"id": "dhq_medical", "location_id": "n4273483395", "demand_units": 2, "priority": 5,
         "required_capability": "medical", "max_response_minutes": 30},
        {"id": "city_marker_general", "location_id": "n90536341", "demand_units": 2, "priority": 4,
         "required_capability": "general", "max_response_minutes": 30},
        {"id": "cmh_medical", "location_id": "w319129156", "demand_units": 1, "priority": 4,
         "required_capability": "medical", "max_response_minutes": 30},
        {"id": "school_general", "location_id": "w319202593", "demand_units": 1, "priority": 3,
         "required_capability": "general", "max_response_minutes": 30},
        {"id": "police_general", "location_id": "n4142371391", "demand_units": 1, "priority": 2,
         "required_capability": "general", "max_response_minutes": 30},
    ]
    definitions = []
    for scenario_id, policy, description in (
        ("normal_conditions", "normal", "Three hypothetical teams on normal road routing"),
        ("flood_aware", "cautious", "Same hypothetical teams/demand on cautious model-exposure routing"),
        ("limited_resources", "conservative", "One hypothetical team unavailable and medical capacity reduced")):
        teams = [dict(team) for team in base_teams]
        if scenario_id == "limited_resources":
            teams[0]["capacity_units"] = 1
            teams[2]["available"] = False
        definition = {"id": scenario_id, "classification": "hypothetical_operational_scenario",
                      "description": description, "routing_policy": policy, "planning_window_minutes": 30,
                      "locations": locations, "teams": teams, "destinations": destinations,
                      "require_all_demand": False}
        definitions.append(Scenario.model_validate(definition).model_dump(mode="json"))
    out = ROOT / "data/processed/module8"
    out.mkdir(parents=True, exist_ok=True)
    source_record = {"classification": "actual_geography_hypothetical_operational_inputs",
                     "facility_source": "data/processed/module2/critical_facilities_epsg32642.geojson",
                     "facility_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                     "city_marker_source": "data/module1/osm/C/extract.osm",
                     "location_warning": "Facility centroids/points and city marker are not verified vehicle entrances",
                     "demand_warning": "No actual incidents, staffing, casualties or population demand represented",
                     "scenarios": definitions}
    (out / "rescue_scenarios.json").write_text(json.dumps(source_record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    start_ids = {team["start_location_id"] for team in base_teams}
    target_ids = {destination["location_id"] for destination in destinations}
    frame = gpd.GeoDataFrame([{"osm_id": location["osm_id"], "name": location["name"], "kind": location["kind"],
        "hypothetical_team_start": location["osm_id"] in start_ids,
        "hypothetical_target": location["osm_id"] in target_ids,
        "geometry": Point(location["coordinate"])} for location in locations], crs=4326).to_crs(32642)
    frame.to_file(out / "rescue_locations.geojson", driver="GeoJSON")
    return {"scenarios": [item["id"] for item in definitions], "real_mapped_locations": len(locations)}


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
