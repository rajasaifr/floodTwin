"""Real local solver integration and safety gates for the Module 3 API."""
import time

from fastapi.testclient import TestClient

from backend.api.main import app


def test_model_registry_and_blocked_historical_run() -> None:
    client = TestClient(app)
    models = client.get("/simulations/models")
    assert models.status_code == 200
    by_id = {item["model_id"]: item for item in models.json()}
    assert by_id["technical_smoke_synthetic"]["runnable"] is True
    assert by_id["nowshera_provisional_60m"]["runnable"] is False
    assert client.get("/simulations/models/nowshera_provisional_60m").json()["input_ready"] is True
    assert client.get("/simulations/models/not-a-model").status_code == 404
    blocked = client.post("/simulations/models/nowshera_provisional_60m/runs")
    assert blocked.status_code == 409
    assert "hydraulic forcing" in blocked.json()["detail"]
    assert client.post("/simulations/models/not-a-model/runs").status_code == 404
    assert client.get("/simulations/runs/not-a-run").status_code == 404
    assert client.get("/simulations/runs/not-a-run/result").status_code == 404


def test_synthetic_solver_run_and_result_metadata() -> None:
    client = TestClient(app)
    started = client.post("/simulations/models/technical_smoke_synthetic/runs")
    assert started.status_code == 202, started.text
    run_id = started.json()["run_id"]
    for _ in range(100):
        response = client.get(f"/simulations/runs/{run_id}")
        assert response.status_code == 200
        if response.json()["status"] != "running":
            break
        time.sleep(0.1)
    assert response.json()["status"] == "complete", response.text
    result = client.get(f"/simulations/runs/{run_id}/result")
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["classification"] == "synthetic_technical_test_only"
    assert body["time_steps"] == 7
    assert body["finite_depth_cells"] > 0
    assert 0 < body["maximum_synthetic_depth_m"] < 1
    assert "not a flood hazard" in body["warning"]
