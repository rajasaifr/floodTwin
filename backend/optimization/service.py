"""Allowlisted scenario orchestration using Module 7 candidate routes."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from backend.optimization.baseline import greedy_assign
from backend.optimization.models import Scenario
from backend.optimization.solver import solve_assignment, summarize
from backend.routing.service import RoutingError, get_engine

ROOT = Path(__file__).resolve().parents[2]
SCENARIO_IDS = {"normal_conditions", "flood_aware", "limited_resources"}
WARNINGS = ["All staffing, capabilities, urgency and demand are hypothetical planning assumptions",
            "Current OSM routes and class-speed travel times are unverified for emergency dispatch",
            "Satellite-model water is exploratory; no road closure or passability has been confirmed"]


class OptimizationError(Exception):
    def __init__(self, message: str, code: int = 422):
        super().__init__(message)
        self.code = code


def scenarios(root: Path = ROOT) -> dict[str, Scenario]:
    path = root / "data/processed/module8/rescue_scenarios.json"
    if not path.is_file():
        raise OptimizationError("Build Module 8 scenarios first", 503)
    records = json.loads(path.read_text(encoding="utf-8"))
    parsed = {item["id"]: Scenario.model_validate(item) for item in records["scenarios"]}
    if set(parsed) != SCENARIO_IDS:
        raise OptimizationError("Scenario registry does not match the allowlist", 503)
    return parsed


class RouteMatrixBuilder:
    def __init__(self, engine=None):
        self.engine = engine if engine is not None else get_engine()
        self.policy_graphs = {}
        self.route_cache = {}

    def route(self, policy: str, source: str, target: str) -> dict:
        key = (policy, source, target)
        if key not in self.route_cache:
            if source == target:
                node = self.engine.graph.nodes[source]
                result = {"reachable": True, "distance_km": 0.0, "estimated_time_min": 0.0,
                          "potentially_exposed_km": 0.0, "near_detected_water_km": 0.0,
                          "unknown_coverage_km": 0.0,
                          "route_geojson": {"type": "Feature", "geometry": {"type": "Point",
                                            "coordinates": [node["lon"], node["lat"]]},
                                            "properties": {"policy": policy, "co_located_on_road_node": True}},
                          "generalized_routing_cost_m": 0.0}
            else:
                if policy not in self.policy_graphs:
                    self.policy_graphs[policy] = self.engine.policy_graph(policy)
                result = self.engine.route_nodes(source, target, policy, weighted_graph=self.policy_graphs[policy])
                if result["reachable"]:
                    result = {**result, "generalized_routing_cost_m": round(sum(
                        self.policy_graphs[policy][u][v]["weight"] for u, v in zip(
                            result["node_ids"][:-1], result["node_ids"][1:])), 3)}
            self.route_cache[key] = result
        return self.route_cache[key]

    def build(self, scenario: Scenario) -> dict:
        locations = {item.osm_id: item for item in scenario.locations}
        snapped = {}
        for location in scenario.locations:
            try:
                snapped[location.osm_id] = self.engine.snap(location.coordinate)
            except RoutingError as exc:
                raise OptimizationError(f"Location {location.osm_id} cannot snap to the cached graph: {exc}") from exc
        matrix = {}
        for team in scenario.teams:
            matrix[team.id] = {}
            for destination in scenario.destinations:
                start = snapped[team.start_location_id]
                finish = snapped[destination.location_id]
                route = self.route(scenario.routing_policy, start["node_id"], finish["node_id"])
                available = route["reachable"] and route.get("estimated_time_min", float("inf")) <= min(
                    scenario.planning_window_minutes, destination.max_response_minutes)
                matrix[team.id][destination.id] = {
                    "route_id": f"{scenario.routing_policy}__{start['node_id']}__{finish['node_id']}",
                    "policy": scenario.routing_policy,
                    "origin_location_id": team.start_location_id, "destination_location_id": destination.location_id,
                    "origin_snap_m": start["distance_m"], "destination_snap_m": finish["distance_m"],
                    "reachable": bool(route["reachable"]), "feasible": bool(available),
                    "reason": None if available else ("response_time_limit" if route["reachable"] else route["reason"]),
                    "distance_km": route.get("distance_km"),
                    "estimated_time_min": route.get("estimated_time_min"),
                    "potentially_exposed_km": route.get("potentially_exposed_km"),
                    "near_detected_water_km": route.get("near_detected_water_km"),
                    "unknown_coverage_km": route.get("unknown_coverage_km"),
                    "route_geojson": route.get("route_geojson"),
                    "generalized_routing_cost_m": route.get("generalized_routing_cost_m"),
                }
        return {"scenario_id": scenario.id, "policy": scenario.routing_policy,
                "classification": "hypothetical_operational_scenario_on_real_osm",
                "locations": {item.osm_id: snapped[item.osm_id] for item in scenario.locations},
                "matrix": matrix,
                "source": {"graph": "data/processed/module7/road_graph.graphml",
                           "graph_osm_sha256": self.engine.metadata["source_sha256"],
                           "exposure": "data/processed/module5/flood_mask.tif",
                           "travel_time": "Module 7 OSM road-class speed assumptions"}}


@lru_cache(maxsize=1)
def get_matrix_builder() -> RouteMatrixBuilder:
    return RouteMatrixBuilder()


def solve_scenario(scenario_id: str, max_seconds: float = 5.0,
                   *, builder: RouteMatrixBuilder | None = None, root: Path = ROOT) -> tuple[dict, dict]:
    if scenario_id not in SCENARIO_IDS:
        raise OptimizationError("Unknown scenario ID", 404)
    scenario = scenarios(root)[scenario_id]
    matrix_record = (builder if builder is not None else get_matrix_builder()).build(scenario)
    matrix = matrix_record["matrix"]
    solved = solve_assignment(scenario, matrix, max_seconds=max_seconds)
    greedy = greedy_assign(scenario, matrix)
    greedy_result = {"algorithm": "urgency_first_nearest_eligible_team", "assignments": greedy,
                     "metrics": summarize(scenario, matrix, greedy)}
    result = {"result_id": scenario.id, "scenario_id": scenario.id,
              "classification": "hypothetical_assignment_with_exploratory_routing",
              "assumptions": scenario.model_dump(mode="json"), "solver": "Google OR-Tools CP-SAT",
              "solver_configuration": {"max_seconds_per_stage": max_seconds, "workers": 1, "random_seed": 42,
                                       "objective": "lexicographic weighted demand served, then travel seconds"},
              "optimization": solved, "greedy_baseline": greedy_result,
              "warnings": WARNINGS,
              "source": matrix_record["source"]}
    return result, matrix_record


def stored_result(result_id: str, root: Path = ROOT) -> dict:
    if result_id not in SCENARIO_IDS:
        raise OptimizationError("Unknown result ID", 404)
    path = root / "data/processed/module8/optimization_results.json"
    if not path.is_file():
        raise OptimizationError("Optimization results have not been generated", 503)
    return json.loads(path.read_text(encoding="utf-8"))["results"][result_id]
