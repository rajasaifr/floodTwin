"""Module 4 validation plus an actual paired SFINCS integration run."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import xarray as xr
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.simulation.interventions.service import (
    DEFAULT_BARRIER, InterventionService, compare_flood_outputs,
    prepare_scenario_pair, validate_intervention,
)
from backend.simulation.service import SimulationError


def test_barrier_validation() -> None:
    assert validate_intervention(DEFAULT_BARRIER)["crest_elevation_m"] == 0.35
    changes = ({"crs": "EPSG:4326"}, {"crest_elevation_m": -1},
               {"crest_elevation_m": float("nan")}, {"geometry": [[0, 0], [0, 10]]},
               {"geometry": [[775600, 3767060], [775600, 3767120]]},
               {"model_id": "nowshera_provisional_60m"})
    for change in changes:
        with pytest.raises(SimulationError):
            validate_intervention({**DEFAULT_BARRIER, **change})
    with pytest.raises(SimulationError):
        validate_intervention({key: value for key, value in DEFAULT_BARRIER.items()
                               if key != "crest_elevation_m"})


def test_pair_inputs_only_change_weir(tmp_path: Path) -> None:
    pair = tmp_path / "pair"
    record = prepare_scenario_pair(DEFAULT_BARRIER, pair)
    assert (pair / "baseline" / "sfincs.inp").is_file()
    assert not (pair / "baseline" / "sfincs.weir").exists()
    assert (pair / "barrier" / "sfincs.weir").is_file()
    assert "weirfile = sfincs.weir" in (pair / "barrier" / "sfincs.inp").read_text()
    assert len(record["shared_input_sha256"]) == 9
    with pytest.raises(SimulationError):
        prepare_scenario_pair(DEFAULT_BARRIER, pair)


def test_real_solver_pair_and_api(tmp_path: Path) -> None:
    client = TestClient(app)
    assert client.get("/interventions/types").status_code == 200
    assert client.post("/interventions/validate", json=DEFAULT_BARRIER).status_code == 200
    blocked = {**DEFAULT_BARRIER, "model_id": "nowshera_provisional_60m"}
    assert client.post("/interventions/validate", json=blocked).status_code == 409
    assert client.post("/interventions/scenarios", json=blocked).status_code == 409
    assert client.post("/interventions/validate", json={**DEFAULT_BARRIER, "crs": "EPSG:4326"}).status_code == 422
    assert client.post("/interventions/scenarios", json={}).status_code == 422
    assert client.get("/interventions/scenarios/not-a-job").status_code == 404
    assert client.get("/interventions/scenarios/not-a-job/comparison").status_code == 404

    started = client.post("/interventions/scenarios", json=DEFAULT_BARRIER)
    assert started.status_code == 201, started.text
    job_id = started.json()["job_id"]
    assert started.json()["status"] == "complete"
    assert all(started.json()["runs"][key]["exit_code"] == 0 for key in ("baseline", "barrier"))
    assert client.get(f"/interventions/scenarios/{job_id}").status_code == 200
    response = client.get(f"/interventions/scenarios/{job_id}/comparison")
    assert response.status_code == 200, response.text
    summary = response.json()
    assert summary["active_comparison_cells"] == 228
    assert summary["maximum_absolute_difference_m"] > 0.01
    assert summary["increased_depth_area_m2"] > 0
    assert summary["decreased_depth_area_m2"] > 0
    assert summary["baseline_flood_area_m2"] == 504000
    assert summary["barrier_flood_area_m2"] == 504000
    assert summary["classification"] == "synthetic_counterfactual_only"

    # Time alignment is mandatory: deliberately modify only a copy of a solver output.
    result_root = Path(__file__).resolve().parents[2] / "results" / "module4" / job_id
    copied = tmp_path / "altered"
    copied.mkdir()
    with xr.open_dataset(result_root / "barrier" / "sfincs_map.nc") as ds:
        altered = ds.load().assign_coords(time=ds.time.values + 60_000_000_000)
        altered.to_netcdf(copied / "sfincs_map.nc")
    with pytest.raises(SimulationError, match="time"):
        compare_flood_outputs(result_root / "baseline", copied)


def test_missing_solver_is_reported(tmp_path: Path) -> None:
    service = InterventionService(tmp_path / "scenarios", tmp_path / "results", tmp_path / "missing.exe")
    with pytest.raises(SimulationError, match="unavailable"):
        service.run(DEFAULT_BARRIER)


def test_process_without_sfincs_outputs_is_failed(tmp_path: Path) -> None:
    service = InterventionService(tmp_path / "scenarios", tmp_path / "results", Path(sys.executable))
    with pytest.raises(SimulationError, match="SFINCS run failed"):
        service.run(DEFAULT_BARRIER)
    manifests = list((tmp_path / "results").glob("*/manifest.json"))
    assert len(manifests) == 1
    assert '"status": "failed"' in manifests[0].read_text(encoding="utf-8")
