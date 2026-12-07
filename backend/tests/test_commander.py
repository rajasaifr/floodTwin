"""Commander tool grounding and mocked Responses API loop."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.commander.models import ChatRequest
from backend.commander.service import CommanderError, CommanderService
from backend.commander.tools import FUNCTIONS, ToolFailure, dispatch, schemas
from backend.commander.verification import grounded_answer, verify_tool_result


class FakeItem:
    def __init__(self, name=None, arguments=None, call_id="call_1"):
        self.type = "function_call" if name else "message"
        self.name, self.arguments, self.call_id = name, json.dumps(arguments or {}), call_id

    def model_dump(self, exclude_none=True):
        return {"type": self.type, "name": self.name, "arguments": self.arguments, "call_id": self.call_id}


class FakeResponses:
    def __init__(self, outputs):
        self.outputs = outputs
        self.inputs = []

    def create(self, **kwargs):
        self.inputs.append(kwargs)
        return self.outputs.pop(0)


def response(call=None, answer=""):
    return SimpleNamespace(status="completed", output=[call] if call else [], output_text=answer)


def configured(monkeypatch, fake):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    monkeypatch.setenv("OPENAI_TIMEOUT_SECONDS", "3")
    return CommanderService(client_factory=lambda **kwargs: SimpleNamespace(responses=fake))


def test_schemas_and_dispatch_validation():
    assert len(schemas()) == len(FUNCTIONS) == 9
    assert all(s["strict"] and s["parameters"]["additionalProperties"] is False for s in schemas())
    with pytest.raises(ToolFailure, match="Unknown"):
        dispatch("read_file", {"path": "C:/secrets"})
    with pytest.raises(ToolFailure, match="Invalid"):
        dispatch("get_project_status", {"path": "C:/secrets"})
    with pytest.raises(ToolFailure, match="Invalid tool arguments"):
        dispatch("optimize_rescue_resources", {"scenario_id": "../other"})
    with pytest.raises(ToolFailure, match="mapped"):
        dispatch("calculate_emergency_route", {"origin_location_id": "../x",
            "destination_location_id": "n90536341", "policy": "cautious"})


def test_real_cached_tools_and_warnings():
    satellite = dispatch("get_satellite_observations", {})
    assert satellite["data"]["iou"] is None
    assert "accuracy" in satellite["warnings"][0].lower()
    impact = dispatch("analyze_flood_impact", {})
    assert impact["data"]["road_km_by_class"]["intersecting_detected_water"] == 0.475133
    barrier = dispatch("compare_barrier_scenarios", {})
    assert barrier["data"]["flood_area_change_m2"] == 0
    assert barrier["classification"] == "simulated_synthetic"
    route = dispatch("calculate_emergency_route", {"origin_location_id": "n4142371391",
        "destination_location_id": "n90536341", "policy": "cautious"})
    assert route["data"]["reachable"] is True
    assert route["classification"] == "mixed"
    optimized = dispatch("optimize_rescue_resources", {"scenario_id": "limited_resources"})
    assert optimized["data"]["solver_status"] == "OPTIMAL"
    assert optimized["data"]["metrics"]["unserved_demand_units"] == 5
    comparison = dispatch("compare_response_scenarios", {})
    assert comparison["data"]["normal_conditions"]["metrics"]["weighted_demand_served"] == 22
    verified = dispatch("verify_result", {"tool_name": "compare_barrier_scenarios"},
                        {"compare_barrier_scenarios": barrier})
    assert verified["data"]["verified_tool"] == "compare_barrier_scenarios"


def test_missing_key_and_bad_model(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    service = CommanderService()
    assert service.status()["status"] == "not_configured"
    with pytest.raises(CommanderError, match="key"):
        service.chat(ChatRequest(message="What is the status?"))
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "your-function-calling-model-id")
    with pytest.raises(CommanderError, match="OPENAI_MODEL"):
        service.chat(ChatRequest(message="What is the status?"))


def test_mocked_tool_loop_evidence_and_continuity(monkeypatch):
    fake = FakeResponses([response(FakeItem("analyze_flood_impact")),
                          response(answer="Mapped roads intersect 0.475133 km of model-detected water."),
                          response(FakeItem("compare_response_scenarios")),
                          response(answer="Normal and cautious both serve 22 weighted units.")])
    service = configured(monkeypatch, fake)
    first = service.chat(ChatRequest(message="Which roads intersect detected water?"))
    assert first["status"] == "completed" and first["tool_calls"][0]["name"] == "analyze_flood_impact"
    assert first["evidence"][0]["source_id"].endswith("impact_summary.json")
    second = service.chat(ChatRequest(message="Compare rescue scenarios", conversation_id=first["conversation_id"]))
    assert second["conversation_id"] == first["conversation_id"]
    assert "trusted_result_summaries" in fake.inputs[2]["input"][0]["content"]
    assert len(service.conversations[first["conversation_id"]].turns) == 2


def test_unsupported_numeric_and_unsafe_answer_fall_back(monkeypatch):
    fake = FakeResponses([response(FakeItem("compare_barrier_scenarios")),
                          response(answer="The barrier protected 9000 homes in Nowshera.")])
    service = configured(monkeypatch, fake)
    result = service.chat(ChatRequest(message="Did the barrier help?"))
    assert "9000" not in result["answer"]
    assert "artificial" in result["warnings"][0].lower()
    assert any("grounding" in warning for warning in result["warnings"])
    assert grounded_answer("This route is guaranteed safe", [dispatch("get_flood_simulations", {})])[1] is False


def test_historical_block_and_tool_failure(monkeypatch):
    service = configured(monkeypatch, FakeResponses([]))
    blocked = service.chat(ChatRequest(message="Reconstruct the historical August 2025 Nowshera flood"))
    assert blocked["status"] == "blocked" and blocked["tool_calls"] == []
    fake = FakeResponses([response(FakeItem("calculate_emergency_route", {"origin_location_id": "../x",
        "destination_location_id": "n90536341", "policy": "normal"}))])
    service = configured(monkeypatch, fake)
    with pytest.raises(CommanderError, match="mapped"):
        service.chat(ChatRequest(message="Route from unsupported location"))


def test_tool_call_limit(monkeypatch):
    fake = FakeResponses([response(FakeItem("get_project_status", call_id=f"call_{i}")) for i in range(5)])
    service = configured(monkeypatch, fake)
    with pytest.raises(CommanderError, match="limit"):
        service.chat(ChatRequest(message="Keep calling tools"))


def test_api_timeout_and_incomplete_response(monkeypatch):
    import httpx
    from openai import APITimeoutError

    class TimedOut:
        def create(self, **kwargs):
            raise APITimeoutError(request=httpx.Request("POST", "https://api.openai.com/v1/responses"))

    service = configured(monkeypatch, TimedOut())
    with pytest.raises(CommanderError, match="timed out") as error:
        service.chat(ChatRequest(message="What is the status?"))
    assert error.value.status_code == 504
    fake = FakeResponses([SimpleNamespace(status="incomplete", output=[], output_text="")])
    service = configured(monkeypatch, fake)
    with pytest.raises(CommanderError, match="did not complete"):
        service.chat(ChatRequest(message="What is the status?"))


def test_backend_endpoints(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    client = TestClient(app)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert client.get("/commander/status").json()["status"] == "not_configured"
    assert len(client.get("/commander/tools").json()["tools"]) == 9
    assert client.post("/commander/chat", json={"message": "status?"}).status_code == 503
    assert client.post("/commander/chat", json={"message": "x"}).status_code == 422
    fake = FakeResponses([response(FakeItem("get_project_status")), response(answer="FloodTwin has technical workflows.")])
    from backend.commander.service import service
    service.client_factory = lambda **kwargs: SimpleNamespace(responses=fake)
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    result = client.post("/commander/chat", json={"message": "What is FloodTwin status?"})
    assert result.status_code == 200 and result.json()["status"] == "completed"
    service.client_factory = None
