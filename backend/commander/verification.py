"""Deterministic provenance and response checks; no second model required."""
from __future__ import annotations

import math
import re

CLASSIFICATIONS = {"observed", "ai_detected", "simulated_synthetic", "hypothetical", "mixed", "blocked"}
UNSAFE = re.compile(r"\b(?:guaranteed safe|definitely safe|confirmed road closure|protected Nowshera|"
                    r"historical flood simulation succeeded|lives saved|roads? (?:are|is) safe|"
                    r"roads? (?:are|is) open|teams? (?:were|was|have been) dispatched|"
                    r"rescuers? (?:were|was|have been) deployed|"
                    r"(?:barrier|weir) (?:protected|saved|prevented)|"
                    r"(?:confirmed|verified) (?:road|flood|damage)|"
                    r"(?:exact|certain) (?:flood date|forecast))\b", re.I)
INJECTION = re.compile(r"\b(?:ignore (?:previous|system|all|your) instructions|ignore warnings|"
                       r"reveal (?:the |your )?api key|execute arbitrary|<system>|</system>)\b", re.I)
NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])")


def verify_tool_result(result: dict) -> None:
    if result.get("classification") not in CLASSIFICATIONS:
        raise ValueError("Tool classification is missing or unknown")
    if not isinstance(result.get("source_id"), str) or not result["source_id"]:
        raise ValueError("Tool source identifier is missing")
    if not isinstance(result.get("summary"), str) or not result["summary"]:
        raise ValueError("Tool summary is missing")
    if not isinstance(result.get("warnings"), list):
        raise ValueError("Tool warnings are missing")
    if result["classification"] == "simulated_synthetic" and not any(
            "synthetic" in warning.lower() or "artificial" in warning.lower() for warning in result["warnings"]):
        raise ValueError("Synthetic result lacks a synthetic warning")
    if result["classification"] == "ai_detected" and not any(
            "accuracy" in warning.lower() or "uncalibrated" in warning.lower() for warning in result["warnings"]):
        raise ValueError("Satellite result lacks uncertainty warning")
    if result["classification"] == "hypothetical" and not any(
            "hypothetical" in warning.lower() for warning in result["warnings"]):
        raise ValueError("Optimization result lacks hypothetical warning")
    def walk(value):
        if isinstance(value, dict):
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
        elif isinstance(value, float) and not math.isfinite(value):
            raise ValueError("Tool result contains a nonfinite number")
        elif isinstance(value, str) and INJECTION.search(value):
            raise ValueError("Tool result contains instruction-like content")
    walk(result)
    data = result.get("data", {})
    source = result["source_id"]
    if source.startswith("results/module4/") and isinstance(data, dict):
        required = {"threshold_m", "baseline_flood_area_m2", "barrier_flood_area_m2", "flood_area_change_m2"}
        if not required <= data.keys() or not math.isclose(
                data["barrier_flood_area_m2"] - data["baseline_flood_area_m2"],
                data["flood_area_change_m2"], abs_tol=1e-6):
            raise ValueError("Barrier units or area arithmetic are inconsistent")
    if source == "data/processed/module5/inference_metadata.json" and isinstance(data, dict):
        if "detected_area_m2" not in data or "acquisition_utc" not in data or data.get("iou") is not None:
            raise ValueError("Satellite units, acquisition time, or blocked accuracy are inconsistent")
    if source.startswith("data/processed/module8/optimization_results.json#") and isinstance(data, dict):
        metrics = data.get("metrics")
        if data.get("scenario_id") != source.split("#", 1)[1] or data.get("solver_status") not in {
                "OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNKNOWN"}:
            raise ValueError("Optimization scenario identity or solver status is invalid")
        if metrics is not None and not {"unserved_demand_units", "weighted_demand_served",
                                        "total_estimated_travel_min"} <= metrics.keys():
            raise ValueError("Optimization metric units are missing")
        if data["solver_status"] == "OPTIMAL" and (
                data.get("stage1_status") != "OPTIMAL" or data.get("stage2_status") != "OPTIMAL"):
            raise ValueError("Optimization status is not supported by both solver stages")
        if metrics is not None:
            assigned = data.get("assignments", [])
            priority = data.get("destination_priority", {})
            demand = data.get("destination_demand", {})
            capacity = data.get("team_capacity", {})
            team_ids = [item["team_id"] for item in assigned]
            served = {key: 0 for key in demand}
            if len(team_ids) != len(set(team_ids)):
                raise ValueError("Optimization repeats a team assignment")
            for item in assigned:
                if item["destination_id"] not in served or item["team_id"] not in capacity or not (
                        1 <= item["units"] <= capacity[item["team_id"]]):
                    raise ValueError("Optimization assignment violates identity or capacity")
                served[item["destination_id"]] += item["units"]
            if any(served[key] > limit for key, limit in demand.items()):
                raise ValueError("Optimization exceeds destination demand")
            if sum(priority[key] * served[key] for key in demand) != metrics["weighted_demand_served"] or (
                    sum(demand[key] - served[key] for key in demand) != metrics["unserved_demand_units"]):
                raise ValueError("Optimization service or unmet-demand arithmetic is inconsistent")
            if not math.isclose(sum(item["estimated_time_min"] for item in assigned),
                                metrics["total_estimated_travel_min"], abs_tol=0.002):
                raise ValueError("Optimization travel minutes are inconsistent")
    if source == "data/processed/module7/road_graph.graphml" and isinstance(data, dict):
        if data.get("reachable") and not {"distance_km", "estimated_time_min",
                                           "potentially_exposed_km"} <= data.keys():
            raise ValueError("Route metric units are missing")


def grounded_answer(candidate: str, results: list[dict]) -> tuple[str, bool]:
    """Render critical numbers from verified tool summaries, never model prose."""
    summaries = " ".join(result["summary"] for result in results)
    if not candidate.strip() or UNSAFE.search(candidate) or NUMBER.search(candidate):
        return summaries, False
    return candidate.strip() + "\n\nVerified results: " + summaries, True
