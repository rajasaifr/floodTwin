"""Run the three allowlisted hypothetical CP-SAT and greedy experiments."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.optimization.service import SCENARIO_IDS, get_matrix_builder, solve_scenario  # noqa: E402


def main() -> dict:
    builder = get_matrix_builder()
    results, matrices, comparison, rows = {}, {}, [], []
    for scenario_id in ("normal_conditions", "flood_aware", "limited_resources"):
        result, matrix = solve_scenario(scenario_id, builder=builder)
        results[scenario_id] = result
        matrices[scenario_id] = matrix
        cp = result["optimization"]
        greedy = result["greedy_baseline"]
        if cp["metrics"] is None:
            raise RuntimeError(f"Preset {scenario_id} has no solved plan: {cp['solver_status']}")
        for method, item in (("cp_sat", cp), ("greedy", greedy)):
            metric = item["metrics"]
            rows.append({"scenario_id": scenario_id, "method": method,
                         "solver_status": cp["solver_status"] if method == "cp_sat" else "HEURISTIC",
                         "served_destinations": metric["served_destinations"],
                         "weighted_demand_served": metric["weighted_demand_served"],
                         "unserved_demand_units": metric["unserved_demand_units"],
                         "total_estimated_travel_min": metric["total_estimated_travel_min"],
                         "maximum_estimated_response_min": metric["maximum_estimated_response_min"],
                         "unreachable_destination_count": len(metric["unreachable_destinations"]),
                         "network_unreachable_destination_count": len(metric["network_unreachable_destinations"]),
                         "solver_runtime_s": cp["solver_runtime_s"] if method == "cp_sat" else ""})
        comparison.append({"scenario_id": scenario_id, "routing_policy": result["assumptions"]["routing_policy"],
                           "team_count_available": sum(t["available"] for t in result["assumptions"]["teams"]),
                           "solver_status": cp["solver_status"],
                           "optimization": {"assignments": [{key: assignment[key] for key in ("team_id", "destination_id", "units", "route_id", "estimated_time_min", "potentially_exposed_km")}
                                                           for assignment in cp["assignments"]], "metrics": cp["metrics"]},
                           "greedy": {"assignments": greedy["assignments"], "metrics": greedy["metrics"]}})
    out = ROOT / "data/processed/module8"
    out.mkdir(parents=True, exist_ok=True)
    (out / "travel_cost_matrices.json").write_text(json.dumps({"classification": "hypothetical_demand_real_osm_routing",
        "matrices": matrices}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "optimization_results.json").write_text(json.dumps({"classification": "hypothetical_operational_experiments",
        "results": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result_dir = ROOT / "results/module8"
    result_dir.mkdir(parents=True, exist_ok=True)
    (result_dir / "scenario_comparison.json").write_text(json.dumps({"classification": "hypothetical_planning",
        "scenarios": comparison}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (result_dir / "optimization_summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(comparison, ensure_ascii=False, indent=2))
    return {"results": results, "matrices": matrices}


if __name__ == "__main__":
    main()
