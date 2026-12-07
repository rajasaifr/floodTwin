"""Deterministic urgency-first nearest-team greedy baseline."""
from __future__ import annotations

from backend.optimization.models import Scenario


def greedy_assign(scenario: Scenario, matrix: dict) -> list[dict]:
    used: set[str] = set()
    assignments: list[dict] = []
    for destination in sorted(scenario.destinations, key=lambda item: (-item.priority, item.id)):
        remaining = destination.demand_units
        while remaining:
            options = []
            for team in scenario.teams:
                if not team.available or team.id in used or destination.required_capability not in team.capabilities:
                    continue
                route = matrix.get(team.id, {}).get(destination.id)
                if route and route.get("feasible") and route.get("estimated_time_min") is not None and route["estimated_time_min"] <= min(
                        destination.max_response_minutes, scenario.planning_window_minutes):
                    options.append((route["estimated_time_min"], team.id, team))
            if not options:
                break
            _, _, team = min(options)
            quantity = min(team.capacity_units, remaining)
            assignments.append({"team_id": team.id, "destination_id": destination.id, "units": quantity,
                                "route_id": matrix[team.id][destination.id]["route_id"]})
            used.add(team.id)
            remaining -= quantity
    return assignments
