"""Verify cached Module 8 geographic, routing and assignment artifacts."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import geopandas as gpd
from PIL import Image
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.optimization.models import Scenario  # noqa: E402
from backend.optimization.solver import summarize, verify_assignments  # noqa: E402


def strict_json(path: Path):
    def reject(value):
        raise ValueError(f"Nonstandard JSON number {value} in {path}")
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject)


def validate(root: Path = ROOT) -> dict:
    out = root / "data/processed/module8"
    scenario_record = strict_json(out / "rescue_scenarios.json")
    source = root / scenario_record["facility_source"]
    assert hashlib.sha256(source.read_bytes()).hexdigest() == scenario_record["facility_sha256"]
    locations = gpd.read_file(out / "rescue_locations.geojson")
    assert locations.crs.to_epsg() == 32642 and len(locations) == 8
    scenario_map = {item["id"]: Scenario.model_validate(item) for item in scenario_record["scenarios"]}
    assert set(scenario_map) == {"normal_conditions", "flood_aware", "limited_resources"}
    assert scenario_map["normal_conditions"].teams == scenario_map["flood_aware"].teams
    assert scenario_map["normal_conditions"].destinations == scenario_map["flood_aware"].destinations
    matrices = strict_json(out / "travel_cost_matrices.json")["matrices"]
    results = strict_json(out / "optimization_results.json")["results"]
    comparisons = strict_json(root / "results/module8/scenario_comparison.json")["scenarios"]
    assert len(results) == len(matrices) == len(comparisons) == 3
    checked_assignments = 0
    for scenario_id, scenario in scenario_map.items():
        matrix = matrices[scenario_id]["matrix"]
        assert len(matrix) == len(scenario.teams)
        assert all(len(row) == len(scenario.destinations) for row in matrix.values())
        for row in matrix.values():
            for route in row.values():
                assert route["feasible"] <= route["reachable"]
                if route["reachable"]:
                    assert route["estimated_time_min"] >= 0 and route["distance_km"] >= 0
                    assert route["route_geojson"] is not None and shape(route["route_geojson"]["geometry"]).is_valid
                else:
                    assert route["distance_km"] is None
        result = results[scenario_id]
        cp = result["optimization"]
        assert cp["solver_status"] == "OPTIMAL" and cp["stage1_status"] == cp["stage2_status"] == "OPTIMAL"
        verify_assignments(scenario, matrix, cp["assignments"])
        assert summarize(scenario, matrix, cp["assignments"]) == cp["metrics"]
        assert cp["objective_value"]["weighted_demand_served"] == cp["metrics"]["weighted_demand_served"]
        assert cp["solver_runtime_s"] >= 0
        assert cp["objective_value"]["minimized_travel_seconds"] == sum(
            math.ceil(item["estimated_time_min"] * 60) for item in cp["assignments"])
        assert summarize(scenario, matrix, result["greedy_baseline"]["assignments"]) == result["greedy_baseline"]["metrics"]
        for assignment in cp["assignments"]:
            route = matrix[assignment["team_id"]][assignment["destination_id"]]
            assert assignment["route_id"] == route["route_id"]
            assert assignment["route_geojson"] == route["route_geojson"]
            if scenario.routing_policy == "conservative":
                assert assignment["potentially_exposed_km"] == 0
            checked_assignments += 1
    with (root / "results/module8/optimization_summary.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
        assert len(rows) == 6
        for row in rows:
            metric = results[row["scenario_id"]]["optimization" if row["method"] == "cp_sat" else "greedy_baseline"]["metrics"]
            assert int(row["unreachable_destination_count"]) == len(metric["unreachable_destinations"])
            assert int(row["network_unreachable_destination_count"]) == len(metric["network_unreachable_destinations"])
    for name in ("rescue_locations", "normal_assignments", "flood_aware_assignments",
                 "limited_resources", "solver_vs_greedy"):
        with Image.open(root / "results/module8/figures" / f"{name}.png") as figure:
            figure.verify()
    return {"status": "PASS", "scenarios": len(results), "assignments_verified": checked_assignments,
            "figures_verified": 5, "solver_statuses": {key: item["optimization"]["solver_status"] for key, item in results.items()},
            "note": "Feasibility independently checked; historical demand and road safety remain unverified"}


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
