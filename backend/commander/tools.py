"""Read-only wrappers around validated FloodTwin services and cached results."""
from __future__ import annotations

from pydantic import ValidationError

from backend.commander.models import EmptyArgs, OptimizationArgs, RouteArgs, VerifyArgs
from backend.commander.verification import verify_tool_result
from backend.impact import service as impact
from backend.optimization import service as optimization
from backend.routing.service import get_engine
from backend.satellite import service as satellite
from backend.simulation.interventions.service import InterventionService
from backend.simulation.service import SimulationService


class ToolFailure(Exception):
    """Controlled tool argument, data, or execution failure."""


WARN_SAT = "AI-detected water is exploratory; local accuracy is unverified and scores are uncalibrated."
WARN_ROUTE = "Candidate route only: model-detected water does not confirm closure or passability; travel time is estimated."
WARN_OPT = "Teams, capacity, urgency and demand are hypothetical; no real dispatch or unmet emergency need is established."
WARN_SYN = "Synthetic artificial-domain SFINCS experiment; it does not establish Nowshera protection or a historical forecast."


def packet(source_id: str, classification: str, summary: str, data: dict | list,
           warnings: list[str]) -> dict:
    result = {"source_id": source_id, "classification": classification, "summary": summary,
              "data": data, "warnings": warnings}
    verify_tool_result(result)
    return result


def get_project_status(_: EmptyArgs) -> dict:
    sat = satellite.status()
    imp = impact.read_summary()
    models = SimulationService().list_models()
    return packet("FloodTwin/modules0-8", "mixed",
                  "Modules 0–8 have technical workflows. August 2025 Nowshera SFINCS reconstruction remains blocked; satellite, impact, routes and rescue plans have separate uncertainty labels.",
                  {"modules": list(range(9)), "satellite_status": sat["status"],
                   "impact_classification": imp["classification"],
                   "sfincs_models": [{"id": m["model_id"], "classification": m["classification"],
                                       "runnable": m["runnable"]} for m in models],
                   "historical_sfincs": "blocked_missing_hydraulic_boundaries_and_channel_geometry"},
                  [WARN_SYN, WARN_SAT, WARN_ROUTE, WARN_OPT])


def get_satellite_observations(_: EmptyArgs) -> dict:
    record = satellite.result(satellite.RESULT_ID)
    metrics = satellite.metrics(satellite.RESULT_ID)
    outputs = record["outputs"]
    return packet("data/processed/module5/inference_metadata.json", "ai_detected",
                  f"Radiance v2 detected {outputs['detected_area_m2']} m² of potential water on the 20 August 2025 Sentinel-1 acquisition; the local accuracy metrics remain blocked.",
                  {"result_id": satellite.RESULT_ID, "acquisition_utc": record["acquisition_utc"],
                   "model_revision": record["model_revision"], "checkpoint_sha256": record["checkpoint_sha256"],
                   "detected_area_m2": outputs["detected_area_m2"], "threshold": outputs["threshold"],
                   "descriptive_unosat_overlap_m2": metrics["descriptive_overlap_area_m2"],
                   "accuracy_status": metrics["status"], "iou": metrics["iou"]}, [WARN_SAT])


def analyze_flood_impact(_: EmptyArgs) -> dict:
    record = impact.read_summary()
    roads = record["roads_length_km_by_class"]
    buildings = record["buildings_by_class"]
    facilities = record["facilities_by_class"]
    return packet("data/processed/module6/impact_summary.json", "ai_detected",
                  f"In the exploratory overlay, {roads['intersecting_detected_water']} km of mapped roads intersect model-detected water; {buildings.get('intersecting_detected_water', 0)} mapped building intersects it and {facilities.get('intersecting_detected_water', 0)} mapped facilities do.",
                  {"road_km_by_class": roads, "buildings_by_class": buildings,
                   "facilities_by_class": facilities, "mapped_facilities": record["inventory"]["mapped_facilities"],
                   "mapped_buildings": record["inventory"]["mapped_buildings"],
                   "near_distance_m": record["near_distance_m"], "osm_retrieved_utc": record["osm_retrieved_utc"]},
                  [WARN_SAT, "Intersection is not confirmed damage, closure, or road safety; OSM inventory is incomplete."])


def get_flood_simulations(_: EmptyArgs) -> dict:
    models = SimulationService().list_models()
    return packet("backend/simulation/service.py:MODEL_REGISTRY", "simulated_synthetic",
                  "Only a synthetic technical SFINCS smoke model is runnable. The Nowshera geographic template has no historical forcing and is blocked.",
                  {"models": [{"model_id": m["model_id"], "classification": m["classification"],
                               "runnable": m["runnable"], "input_ready": m["input_ready"]} for m in models],
                   "historical_reconstruction": "blocked"}, [WARN_SYN])


def compare_barrier_scenarios(_: EmptyArgs) -> dict:
    from json import loads
    from backend.simulation.service import ROOT
    latest = ROOT / "results/module4/latest_job.json"
    if not latest.is_file():
        raise ToolFailure("No validated barrier comparison is available")
    job_id = loads(latest.read_text(encoding="utf-8"))["job_id"]
    service = InterventionService()
    record = service.comparison(job_id)
    if record["classification"] != "synthetic_counterfactual_only":
        raise ToolFailure("Barrier result classification is invalid")
    return packet(f"results/module4/{job_id}/comparison/summary.json", "simulated_synthetic",
                  f"In the artificial SFINCS test, flood area above {record['threshold_m']} m was {record['baseline_flood_area_m2']} m² in both scenarios. Depth decreased in {record['decreased_depth_area_m2']} m² and increased in {record['increased_depth_area_m2']} m².",
                  {key: record[key] for key in ("threshold_m", "baseline_flood_area_m2", "barrier_flood_area_m2",
                          "flood_area_change_m2", "decreased_depth_area_m2", "increased_depth_area_m2",
                          "maximum_depth_decrease_m", "maximum_depth_increase_m")}, [WARN_SYN])


def calculate_emergency_route(args: RouteArgs) -> dict:
    registry = optimization.scenarios()
    locations = {place.osm_id: place for place in registry["normal_conditions"].locations}
    if args.origin_location_id not in locations or args.destination_location_id not in locations:
        raise ToolFailure("Route locations must be one of the mapped Module 8 OSM location IDs")
    route = get_engine().route(locations[args.origin_location_id].coordinate,
                               locations[args.destination_location_id].coordinate, args.policy)
    data = {key: route.get(key) for key in ("reachable", "policy", "distance_km", "estimated_time_min",
            "potentially_exposed_km", "near_detected_water_km", "unknown_coverage_km", "reason")}
    data.update(origin_location_id=args.origin_location_id, destination_location_id=args.destination_location_id)
    summary = (f"Candidate {args.policy} route is {route['distance_km']} km with estimated travel {route['estimated_time_min']} min and {route['potentially_exposed_km']} km intersecting model-detected water."
               if route["reachable"] else f"No candidate route is reachable under the {args.policy} policy.")
    return packet("data/processed/module7/road_graph.graphml", "mixed", summary, data, [WARN_ROUTE, WARN_SAT])


def optimize_rescue_resources(args: OptimizationArgs) -> dict:
    result = optimization.stored_result(args.scenario_id)
    solved = result["optimization"]
    metrics = solved["metrics"]
    if metrics is None:
        summary = f"Stored {args.scenario_id} solution has solver status {solved['solver_status']}; no allocation is available."
    else:
        summary = (f"Stored {args.scenario_id} CP-SAT status is {solved['solver_status']}; "
                   f"weighted hypothetical demand served is {metrics['weighted_demand_served']}, "
                   f"unserved demand is {metrics['unserved_demand_units']} units, and summed estimated travel is "
                   f"{metrics['total_estimated_travel_min']} min.")
    assignments = [{key: item[key] for key in ("team_id", "destination_id", "units", "route_id",
                   "estimated_time_min", "potentially_exposed_km")} for item in solved["assignments"]]
    return packet(f"data/processed/module8/optimization_results.json#{args.scenario_id}", "hypothetical", summary,
                  {"scenario_id": args.scenario_id, "routing_policy": result["assumptions"]["routing_policy"],
                   "solver_status": solved["solver_status"], "solver_runtime_s": solved["solver_runtime_s"],
                   "stage1_status": solved["stage1_status"], "stage2_status": solved["stage2_status"],
                   "destination_priority": {item["id"]: item["priority"] for item in result["assumptions"]["destinations"]},
                   "destination_demand": {item["id"]: item["demand_units"] for item in result["assumptions"]["destinations"]},
                   "team_capacity": {item["id"]: item["capacity_units"] for item in result["assumptions"]["teams"]},
                   "metrics": metrics, "assignments": assignments}, [WARN_OPT, WARN_ROUTE])


def compare_response_scenarios(_: EmptyArgs) -> dict:
    normal = optimization.stored_result("normal_conditions")
    cautious = optimization.stored_result("flood_aware")
    limited = optimization.stored_result("limited_resources")
    records = {item["scenario_id"]: item for item in (normal, cautious, limited)}
    compact = {}
    for key, item in records.items():
        solution = item["optimization"]
        compact[key] = {"status": solution["solver_status"], "metrics": solution["metrics"],
                        "assignments": [{"team_id": a["team_id"], "destination_id": a["destination_id"],
                                         "units": a["units"], "estimated_time_min": a["estimated_time_min"],
                                         "potentially_exposed_km": a["potentially_exposed_km"]}
                                        for a in solution["assignments"]]}
    n = compact["normal_conditions"]["metrics"]
    c = compact["flood_aware"]["metrics"]
    l = compact["limited_resources"]["metrics"]
    return packet("results/module8/scenario_comparison.json", "hypothetical",
                  f"Normal and cautious plans each serve weighted demand {n['weighted_demand_served']} with {n['unserved_demand_units']} unmet units; estimated travel rises from {n['total_estimated_travel_min']} to {c['total_estimated_travel_min']} min. Limited resources leave {l['unserved_demand_units']} units unmet.",
                  compact, [WARN_OPT, WARN_ROUTE])


FUNCTIONS = {"get_project_status": (EmptyArgs, get_project_status),
             "get_satellite_observations": (EmptyArgs, get_satellite_observations),
             "analyze_flood_impact": (EmptyArgs, analyze_flood_impact),
             "get_flood_simulations": (EmptyArgs, get_flood_simulations),
             "compare_barrier_scenarios": (EmptyArgs, compare_barrier_scenarios),
             "calculate_emergency_route": (RouteArgs, calculate_emergency_route),
             "optimize_rescue_resources": (OptimizationArgs, optimize_rescue_resources),
             "compare_response_scenarios": (EmptyArgs, compare_response_scenarios),
             "verify_result": (VerifyArgs, None)}

TOOL_DESCRIPTIONS = {
    "get_project_status": "Report project capability status, blocked historical SFINCS reconstruction, and module classifications. No exposure totals.",
    "get_satellite_observations": "Read Sentinel-1 acquisition time, Radiance water detection area, model provenance, and UNOSAT descriptive overlap. No roads or buildings.",
    "analyze_flood_impact": "Answer questions about roads intersecting or near AI-detected water, mapped buildings, hospitals, schools, facilities, and exploratory infrastructure exposure totals.",
    "get_flood_simulations": "List allowlisted SFINCS model configurations and which synthetic or historical models can run.",
    "compare_barrier_scenarios": "Read the saved paired artificial-grid SFINCS baseline and barrier depth and flood-area comparison. Synthetic only.",
    "calculate_emergency_route": "Calculate a candidate normal, cautious, or conservative road route between allowlisted mapped Nowshera location IDs. No safety guarantee.",
    "optimize_rescue_resources": "Read one saved hypothetical OR-Tools rescue assignment scenario and its weighted demand, unmet demand, status and travel estimates.",
    "compare_response_scenarios": "Compare all saved hypothetical rescue assignment scenarios: normal conditions, flood-aware, and limited resources.",
    "verify_result": "Recheck a recent tool result already used in this conversation; requires the exact prior tool name.",
}


def schemas() -> list[dict]:
    definitions = []
    for name, (model, _) in FUNCTIONS.items():
        if model is RouteArgs:
            properties = {"origin_location_id": {"type": "string"}, "destination_location_id": {"type": "string"},
                          "policy": {"type": "string", "enum": ["normal", "cautious", "conservative"]}}
        elif model is OptimizationArgs:
            properties = {"scenario_id": {"type": "string", "enum": sorted(optimization.SCENARIO_IDS)}}
        elif model is VerifyArgs:
            properties = {"tool_name": {"type": "string", "enum": [key for key in FUNCTIONS if key != "verify_result"]}}
        else:
            properties = {}
        definitions.append({"type": "function", "name": name, "description": TOOL_DESCRIPTIONS[name],
                            "strict": True, "parameters": {"type": "object", "properties": properties,
                            "required": list(properties), "additionalProperties": False}})
    return definitions


def dispatch(name: str, arguments: dict, recent: dict[str, dict] | None = None) -> dict:
    if name not in FUNCTIONS:
        raise ToolFailure("Unknown Commander tool")
    model, function = FUNCTIONS[name]
    try:
        args = model.model_validate(arguments)
    except ValidationError as exc:
        raise ToolFailure("Invalid tool arguments: " + "; ".join(error["msg"] for error in exc.errors())) from exc
    if name == "verify_result":
        target = (recent or {}).get(args.tool_name)
        if target is None:
            raise ToolFailure("No trusted recent result for that tool")
        verify_tool_result(target)
        return packet("verification:" + target["source_id"], target["classification"],
                      "The referenced cached tool result passed provenance, classification and finite-number checks.",
                      {"verified_tool": args.tool_name, "source_id": target["source_id"]}, target["warnings"])
    try:
        result = function(args)
        verify_tool_result(result)
        return result
    except ToolFailure:
        raise
    except Exception as exc:
        raise ToolFailure(f"{name} unavailable: {type(exc).__name__}") from exc
