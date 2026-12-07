"""Module 8 CP-SAT, hypothetical inputs, routing integration and API checks."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.api.main import app
from backend.optimization.baseline import greedy_assign
from backend.optimization.models import Scenario
from backend.optimization.service import RouteMatrixBuilder, scenarios, solve_scenario
from backend.optimization.solver import solve_assignment, summarize, verify_assignments

ROOT = Path(__file__).resolve().parents[2]


def synthetic(require_all=False) -> Scenario:
    return Scenario.model_validate({"id": "unit_test", "classification": "hypothetical_operational_scenario",
        "description": "Test fixture only", "routing_policy": "normal", "planning_window_minutes": 30,
        "locations": [{"osm_id": "n1", "name": "A", "kind": "test", "coordinate": [71.97, 34.01]},
                      {"osm_id": "n2", "name": "B", "kind": "test", "coordinate": [71.98, 34.01]}],
        "teams": [{"id": "med", "start_location_id": "n1", "capacity_units": 2,
                   "capabilities": ["medical"], "available": True},
                  {"id": "general", "start_location_id": "n2", "capacity_units": 1,
                   "capabilities": ["general"], "available": True}],
        "destinations": [{"id": "urgent", "location_id": "n2", "demand_units": 2, "priority": 5,
                          "required_capability": "medical", "max_response_minutes": 30},
                         {"id": "lower", "location_id": "n1", "demand_units": 1, "priority": 2,
                          "required_capability": "general", "max_response_minutes": 30}],
        "require_all_demand": require_all})


def route(time=5, feasible=True, reachable=True):
    return {"route_id": "test_route", "feasible": feasible, "reachable": reachable,
            "estimated_time_min": time if reachable else None,
            "distance_km": 1.0 if reachable else None, "potentially_exposed_km": 0.0,
            "unknown_coverage_km": 0.0,
            "route_geojson": {"type": "Feature", "geometry": {"type": "LineString",
                              "coordinates": [[71.97, 34.01], [71.98, 34.01]]}, "properties": {}}}


def matrix():
    return {"med": {"urgent": route(), "lower": route()},
            "general": {"urgent": route(), "lower": route(time=3)}}


def test_input_validation_and_references() -> None:
    bad = synthetic().model_dump(mode="json")
    bad["locations"][0]["coordinate"] = [0, 0]
    with pytest.raises(ValidationError, match="Nowshera"):
        Scenario.model_validate(bad)
    bad = synthetic().model_dump(mode="json")
    bad["teams"][0]["start_location_id"] = "missing"
    with pytest.raises(ValidationError, match="not mapped"):
        Scenario.model_validate(bad)
    bad = synthetic().model_dump(mode="json")
    bad["teams"][0]["capacity_units"] = 0
    with pytest.raises(ValidationError):
        Scenario.model_validate(bad)


def test_optimal_constraints_and_objective() -> None:
    scenario, costs = synthetic(), matrix()
    answer = solve_assignment(scenario, costs)
    assert answer["solver_status"] == answer["stage1_status"] == answer["stage2_status"] == "OPTIMAL"
    assert answer["metrics"]["weighted_demand_served"] == 12
    assert answer["metrics"]["unserved_demand_units"] == 0
    assert answer["objective_value"]["weighted_demand_served"] == 12
    verify_assignments(scenario, costs, answer["assignments"])
    assert {a["team_id"] for a in answer["assignments"]} == {"med", "general"}
    assert answer["assignments"] == solve_assignment(scenario, costs)["assignments"]


def test_unreachable_time_limit_and_missing_routing() -> None:
    costs = matrix()
    costs["med"]["urgent"] = route(feasible=False, reachable=False)
    result = solve_assignment(synthetic(), costs)
    assert result["metrics"]["unserved_demand_units"] >= 2
    assert "urgent" in result["metrics"]["unreachable_destinations"]
    costs = matrix()
    costs["med"]["urgent"] = route(time=40, feasible=True)
    result = solve_assignment(synthetic(), costs)
    assert result["metrics"]["unserved_demand_units"] >= 2
    costs = {"med": {}, "general": {}}
    result = solve_assignment(synthetic(), costs)
    assert result["metrics"]["unserved_demand_units"] == 3
    assert result["metrics"]["network_unreachable_destinations"] == ["urgent", "lower"]


def test_infeasible_full_demand_and_verifier_rejects_bad_plan() -> None:
    costs = matrix()
    costs["med"]["urgent"] = route(feasible=False, reachable=False)
    result = solve_assignment(synthetic(require_all=True), costs)
    assert result["solver_status"] == "INFEASIBLE" and result["metrics"] is None
    with pytest.raises(ValueError, match="uniqueness"):
        verify_assignments(synthetic(), matrix(), [
            {"team_id": "med", "destination_id": "urgent", "units": 1},
            {"team_id": "med", "destination_id": "lower", "units": 1}])
    with pytest.raises(ValueError, match="capacity"):
        verify_assignments(synthetic(), matrix(), [{"team_id": "general", "destination_id": "lower", "units": 2}])


def test_greedy_baseline_is_feasible() -> None:
    scenario, costs = synthetic(), matrix()
    greedy = greedy_assign(scenario, costs)
    verify_assignments(scenario, costs, greedy)
    assert summarize(scenario, costs, greedy)["weighted_demand_served"] <= solve_assignment(
        scenario, costs)["metrics"]["weighted_demand_served"]
    assert greedy_assign(scenario, {"med": {}, "general": {}}) == []


def test_real_graph_matrix_conservative_and_reproducibility() -> None:
    registry = scenarios()
    builder = RouteMatrixBuilder()
    limited = registry["limited_resources"]
    record = builder.build(limited)
    cache_size = len(builder.route_cache)
    assert builder.build(limited)["matrix"] == record["matrix"]
    assert len(builder.route_cache) == cache_size
    assert all(item["potentially_exposed_km"] == 0 for row in record["matrix"].values()
               for item in row.values() if item["reachable"])
    solved, _ = solve_scenario("limited_resources", builder=builder)
    stored = json.loads((ROOT / "data/processed/module8/optimization_results.json").read_text(encoding="utf-8"))["results"]["limited_resources"]
    assert solved["optimization"]["solver_status"] == "OPTIMAL"
    assert solved["optimization"]["assignments"] == stored["optimization"]["assignments"]
    assert solved["optimization"]["metrics"] == stored["optimization"]["metrics"]
    assert len(solved["optimization"]["metrics"]["unreachable_destinations"]) == 3
    assert solved["optimization"]["metrics"]["network_unreachable_destinations"] == []


def test_backend_allowlist_and_results() -> None:
    client = TestClient(app)
    assert client.get("/optimization/status").json()["status"] == "ready_hypothetical"
    assert len(client.get("/optimization/scenarios").json()["scenarios"]) == 3
    assert client.get("/optimization/results/normal_conditions").json()["optimization"]["solver_status"] == "OPTIMAL"
    assert client.get("/optimization/results/unknown").status_code == 404
    assert client.post("/optimization/solve", json={"scenario_id": "unknown"}).status_code == 422
    assert client.post("/optimization/solve", json={"scenario_id": "normal_conditions", "max_solver_seconds": 100}).status_code == 422
    solved = client.post("/optimization/solve", json={"scenario_id": "normal_conditions"})
    assert solved.status_code == 200 and solved.json()["optimization"]["solver_status"] == "OPTIMAL"
    compared = client.post("/optimization/compare", json={"scenario_id": "flood_aware"})
    assert compared.status_code == 200
    assert compared.json()["optimization"]["metrics"]["weighted_demand_served"] == 22
