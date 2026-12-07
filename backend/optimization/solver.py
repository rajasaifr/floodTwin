"""Two-stage CP-SAT assignment: weighted service first, travel seconds second."""
from __future__ import annotations

import math
import json
import subprocess
import sys
from collections import defaultdict

from backend.optimization.models import Scenario


def _feasible_pairs(scenario: Scenario, matrix: dict):
    for team in scenario.teams:
        for destination in scenario.destinations:
            if team.available and destination.required_capability in team.capabilities:
                route = matrix.get(team.id, {}).get(destination.id)
                if (route is not None and route.get("feasible") and
                        route["estimated_time_min"] <= min(destination.max_response_minutes,
                                                              scenario.planning_window_minutes)):
                    yield team, destination, route


def verify_assignments(scenario: Scenario, matrix: dict, assignments: list[dict]) -> None:
    """Independent arithmetic verification of a returned CP-SAT or greedy plan."""
    team_by_id = {team.id: team for team in scenario.teams}
    destination_by_id = {item.id: item for item in scenario.destinations}
    used = set()
    served = defaultdict(int)
    for assignment in assignments:
        team_id, destination_id, units = assignment["team_id"], assignment["destination_id"], assignment["units"]
        if team_id not in team_by_id or destination_id not in destination_by_id:
            raise ValueError("Assignment references an unknown team or destination")
        team, destination = team_by_id[team_id], destination_by_id[destination_id]
        route = matrix.get(team_id, {}).get(destination_id)
        if team_id in used or not team.available or not 1 <= units <= team.capacity_units:
            raise ValueError("Team availability, uniqueness or capacity violated")
        if destination.required_capability not in team.capabilities or not route or not route.get("feasible"):
            raise ValueError("Capability or route feasibility violated")
        if route["estimated_time_min"] > min(destination.max_response_minutes, scenario.planning_window_minutes):
            raise ValueError("Response time limit violated")
        used.add(team_id)
        served[destination_id] += units
    if any(served[item.id] > item.demand_units for item in scenario.destinations):
        raise ValueError("Destination demand exceeded")
    if scenario.require_all_demand and any(served[item.id] != item.demand_units for item in scenario.destinations):
        raise ValueError("Mandatory full demand was not served")


def summarize(scenario: Scenario, matrix: dict, assignments: list[dict]) -> dict:
    verify_assignments(scenario, matrix, assignments)
    served = defaultdict(int)
    times = []
    for item in assignments:
        served[item["destination_id"]] += item["units"]
        times.append(matrix[item["team_id"]][item["destination_id"]]["estimated_time_min"])
    unmet = {item.id: item.demand_units - served[item.id] for item in scenario.destinations}
    def feasible_for(team, item):
        route = matrix.get(team.id, {}).get(item.id, {})
        return bool(route.get("feasible") and route.get("estimated_time_min") is not None and
                    route["estimated_time_min"] <= min(item.max_response_minutes, scenario.planning_window_minutes))

    unreachable = [item.id for item in scenario.destinations if not any(
        team.available and item.required_capability in team.capabilities and
        matrix.get(team.id, {}).get(item.id, {}).get("reachable") for team in scenario.teams)]
    no_road_route = [item.id for item in scenario.destinations if not any(
        team.available and matrix.get(team.id, {}).get(item.id, {}).get("reachable")
        for team in scenario.teams)]
    unserviceable = [item.id for item in scenario.destinations if not any(
        team.available and item.required_capability in team.capabilities and feasible_for(team, item)
        for team in scenario.teams)]
    return {"served_destinations": sum(served[item.id] > 0 for item in scenario.destinations),
            "fully_served_destinations": sum(unmet[item.id] == 0 for item in scenario.destinations),
            "weighted_demand_served": sum(item.priority * served[item.id] for item in scenario.destinations),
            "weighted_unmet_penalty": sum(item.priority * unmet[item.id] for item in scenario.destinations),
            "unserved_demand_units": sum(unmet.values()), "unmet_by_destination": unmet,
            "unreachable_destinations": unreachable,
            "network_unreachable_destinations": no_road_route,
            "unserviceable_destinations": unserviceable,
            "total_estimated_travel_min": round(sum(times), 3),
            "maximum_estimated_response_min": round(max(times, default=0), 3)}


def solve_assignment(scenario: Scenario, matrix: dict, max_seconds: float = 5.0) -> dict:
    if not 0.1 <= max_seconds <= 10:
        raise ValueError("Solver time limit must be 0.1-10 seconds per stage")
    # The pip OR-Tools wheel and conda PyTorch can load incompatible native
    # libraries on Windows. Keep CP-SAT in a clean process after torch loads.
    if "torch" in sys.modules:
        payload = json.dumps({"scenario": scenario.model_dump(mode="json"),
                              "matrix": matrix, "max_seconds": max_seconds})
        completed = subprocess.run([sys.executable, "-m", "backend.optimization.solver_worker"],
                                   input=payload, text=True, capture_output=True, timeout=30)
        if completed.returncode:
            raise RuntimeError(f"CP-SAT worker failed: {completed.stderr.strip()}")
        return json.loads(completed.stdout)
    return _solve_assignment_local(scenario, matrix, max_seconds)


def _solve_assignment_local(scenario: Scenario, matrix: dict, max_seconds: float = 5.0) -> dict:
    from ortools.sat.python import cp_model
    if not 0.1 <= max_seconds <= 10:
        raise ValueError("Solver time limit must be 0.1–10 seconds per stage")
    model = cp_model.CpModel()
    pairs = list(_feasible_pairs(scenario, matrix))
    assigned = {}
    units = {}
    for team, destination, _ in pairs:
        key = (team.id, destination.id)
        assigned[key] = model.new_bool_var(f"assign_{team.id}_{destination.id}")
        units[key] = model.new_int_var(0, team.capacity_units, f"units_{team.id}_{destination.id}")
        model.add(units[key] <= team.capacity_units * assigned[key])
        model.add(units[key] >= assigned[key])
    for team in scenario.teams:
        model.add(sum(assigned[key] for key in assigned if key[0] == team.id) <= 1)
    unmet = {}
    for destination in scenario.destinations:
        unmet[destination.id] = model.new_int_var(0, destination.demand_units, f"unmet_{destination.id}")
        model.add(sum(units[key] for key in units if key[1] == destination.id) + unmet[destination.id]
                  == destination.demand_units)
        if scenario.require_all_demand:
            model.add(unmet[destination.id] == 0)
    weighted = sum(destination.priority * units[key]
                   for key in units for destination in scenario.destinations if destination.id == key[1])
    model.maximize(weighted)

    def new_solver():
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = max_seconds
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 42
        return solver

    first = new_solver()
    stage1 = first.solve(model)
    if stage1 not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {"solver_status": first.status_name(stage1), "stage1_status": first.status_name(stage1),
                "stage2_status": "NOT_RUN", "solver_runtime_s": round(first.wall_time, 6),
                "assignments": [], "metrics": None, "objective_value": None}
    best_weight = int(first.value(weighted))
    model.add(weighted == best_weight)
    travel_seconds = sum(math.ceil(route["estimated_time_min"] * 60) * assigned[(team.id, destination.id)]
                         for team, destination, route in pairs)
    model.minimize(travel_seconds)
    second = new_solver()
    stage2 = second.solve(model)
    if stage2 not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        # Stage 1 produced a feasible assignment. Keep it and report that the
        # travel-time tie-break was not solved, without claiming optimality.
        solution, final_status = first, "FEASIBLE"
    else:
        solution = second
        final_status = "OPTIMAL" if stage1 == stage2 == cp_model.OPTIMAL else "FEASIBLE"
    assignments = []
    for team, destination, route in pairs:
        key = (team.id, destination.id)
        if solution.value(assigned[key]):
            assignments.append({"team_id": team.id, "destination_id": destination.id,
                                "units": int(solution.value(units[key])), "route_id": route["route_id"],
                                "route_geojson": route["route_geojson"],
                                "distance_km": route["distance_km"],
                                "estimated_time_min": route["estimated_time_min"],
                                "potentially_exposed_km": route["potentially_exposed_km"],
                                "unknown_coverage_km": route["unknown_coverage_km"]})
    assignments.sort(key=lambda item: (item["destination_id"], item["team_id"]))
    verify_assignments(scenario, matrix, assignments)
    metrics = summarize(scenario, matrix, assignments)
    return {"solver_status": final_status, "stage1_status": first.status_name(stage1),
            "stage2_status": second.status_name(stage2),
            "solver_runtime_s": round(first.wall_time + second.wall_time, 6),
            "assignments": assignments, "metrics": metrics,
            "objective_value": {"weighted_demand_served": best_weight,
                                "minimized_travel_seconds": sum(math.ceil(item["estimated_time_min"] * 60)
                                                               for item in assignments) if stage2 in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None}}
