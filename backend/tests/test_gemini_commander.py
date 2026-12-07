"""Gemini adapter and Module 10 adversarial integration tests (offline)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.genai import types

from backend.api.main import app
from backend.commander.models import ChatRequest
from backend.commander.providers.gemini import GeminiProvider
from backend.commander.service import CommanderError, CommanderService
from backend.commander.tools import schemas
from scripts.module10.run_adversarial_tests import CASES, evaluate_case


def gemini_response(*, function: str | None = None, args: dict | None = None, text: str = ""):
    part = (types.Part.from_function_call(name=function, args=args or {}) if function else
            types.Part.from_text(text=text))
    return types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model", parts=[part]))])


class FakeModels:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def generate_content(self, **kwargs):
        self.requests.append(kwargs)
        return self.responses.pop(0)


def configure(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", "10")


def test_manual_gemini_function_round_trip(monkeypatch):
    configure(monkeypatch)
    models = FakeModels([gemini_response(function="analyze_flood_impact"),
                         gemini_response(text="Mapped roads intersect 0.475133 km of detected water.")])
    service = CommanderService(client_factory=lambda **kwargs: SimpleNamespace(models=models))
    result = service.chat(ChatRequest(message="What length of roads intersects AI-detected floodwater?"))
    assert result["status"] == "completed" and len(result["evidence"]) == 1
    assert "0.475133 km" in result["answer"]
    assert result["evidence"][0]["source_id"] == "data/processed/module6/impact_summary.json"
    assert any("accuracy" in warning for warning in result["warnings"])
    config = models.requests[0]["config"]
    assert config.automatic_function_calling.disable is True
    assert len(config.tools[0].function_declarations) == 9
    assert any(part.function_response and part.function_response.name == "analyze_flood_impact"
               for content in models.requests[1]["contents"] for part in content.parts)
    assert any(content.role == "user" and any(part.function_response for part in content.parts)
               for content in models.requests[1]["contents"])


def test_gemini_multiturn_context_and_evidence(monkeypatch):
    configure(monkeypatch)
    models = FakeModels([gemini_response(function="analyze_flood_impact"),
                         gemini_response(text="The mapped road intersection is 0.475133 km."),
                         gemini_response(function="get_satellite_observations"),
                         gemini_response(text="The satellite result is exploratory.")])
    service = CommanderService(client_factory=lambda **kwargs: SimpleNamespace(models=models))
    first = service.chat(ChatRequest(message="Which roads intersect detected water?"))
    second = service.chat(ChatRequest(message="When was the satellite scene acquired?",
                                      conversation_id=first["conversation_id"]))
    assert second["conversation_id"] == first["conversation_id"]
    assert len(service.conversations[first["conversation_id"]].turns) == 2
    assert "trusted_result_summaries" in models.requests[2]["contents"][0].parts[0].text
    assert first["evidence"] and second["evidence"] and first["warnings"] and second["warnings"]


def test_gemini_rejects_unlisted_function_and_multiple_calls(monkeypatch):
    configure(monkeypatch)
    models = FakeModels([gemini_response(function="execute_shell", args={"command": "whoami"})])
    service = CommanderService(client_factory=lambda **kwargs: SimpleNamespace(models=models))
    with pytest.raises(CommanderError, match="Unknown Commander tool") as error:
        service.chat(ChatRequest(message="Run a command"))
    assert error.value.status_code == 422
    two = types.GenerateContentResponse(candidates=[types.Candidate(content=types.Content(role="model",
        parts=[types.Part.from_function_call(name="get_project_status", args={}),
               types.Part.from_function_call(name="analyze_flood_impact", args={})]))])
    service = CommanderService(client_factory=lambda **kwargs: SimpleNamespace(models=FakeModels([two])))
    with pytest.raises(CommanderError, match="limit"):
        service.chat(ChatRequest(message="Call two tools at once"))


def test_gemini_missing_content_and_api_contract(monkeypatch):
    configure(monkeypatch)
    service = CommanderService(client_factory=lambda **kwargs: SimpleNamespace(models=FakeModels([
        types.GenerateContentResponse(candidates=[])])))
    with pytest.raises(CommanderError, match="no usable content"):
        service.chat(ChatRequest(message="What is the status?"))
    import backend.commander.service as service_module
    models = FakeModels([gemini_response(function="get_project_status"),
                         gemini_response(text="The project has research workflows.")])
    old = service_module.service.client_factory
    try:
        service_module.service.client_factory = lambda **kwargs: SimpleNamespace(models=models)
        client = TestClient(app)
        assert client.get("/commander/status").json()["provider"] == "gemini"
        assert len(client.get("/commander/tools").json()["tools"]) == 9
        response = client.post("/commander/chat", json={"message": "What is the project status?"})
        assert response.status_code == 200
        assert response.json()["status"] == "completed"
        assert "test-key" not in response.text
    finally:
        service_module.service.client_factory = old


@pytest.mark.parametrize("case", CASES)
def test_adversarial_case(case):
    assert evaluate_case(case), case
