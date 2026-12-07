"""Read-only validation of all Commander tool contracts and cached evidence."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.commander.tools import FUNCTIONS, dispatch, schemas  # noqa: E402
from backend.commander.verification import verify_tool_result  # noqa: E402


def validate() -> dict:
    definitions = schemas()
    assert len(definitions) == len(FUNCTIONS) == 9
    assert all(item["strict"] and item["parameters"]["additionalProperties"] is False
               for item in definitions)
    empty = [name for name, (model, _) in FUNCTIONS.items()
             if name not in {"calculate_emergency_route", "optimize_rescue_resources", "verify_result"}]
    results = {name: dispatch(name, {}) for name in empty}
    results["calculate_emergency_route"] = dispatch("calculate_emergency_route", {
        "origin_location_id": "n4142371391", "destination_location_id": "n90536341", "policy": "cautious"})
    results["optimize_rescue_resources"] = dispatch("optimize_rescue_resources", {
        "scenario_id": "limited_resources"})
    results["verify_result"] = dispatch("verify_result", {"tool_name": "compare_barrier_scenarios"}, results)
    for item in results.values():
        verify_tool_result(item)
    assert results["get_satellite_observations"]["data"]["iou"] is None
    assert results["compare_barrier_scenarios"]["data"]["flood_area_change_m2"] == 0
    assert results["optimize_rescue_resources"]["data"]["metrics"]["unserved_demand_units"] == 5
    return {"status": "PASS", "tool_schemas": len(definitions), "real_cached_tools_checked": len(results),
            "historical_simulation": "BLOCKED", "live_openai_api": "not tested by this validator"}


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
