"""Allowlisted local SFINCS runner and result reader for development use."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import netCDF4  # noqa: F401 - initialize the C extension before API worker threads
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
MODEL_ROOT = ROOT / "models" / "sfincs"
RUN_ROOT = ROOT / "results" / "module3" / "runs"
MODEL_REGISTRY = {
    "technical_smoke_synthetic": {"classification": "synthetic_technical_test_only", "runnable": True},
    "nowshera_provisional_60m": {"classification": "unforced_geographic_template_not_a_simulation", "runnable": False},
}
INPUTS = ("sfincs.inp", "sfincs.dep", "sfincs.msk", "sfincs.ind", "sfincs.man",
          "sfincs.bnd", "sfincs.bzs", "sfincs.src", "sfincs.dis", "sfincs.obs")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SimulationError(Exception):
    """Controlled model or run error."""


class SimulationService:
    def __init__(self, *, model_root: Path = MODEL_ROOT, run_root: Path = RUN_ROOT,
                 executable: Path | None = None):
        self.model_root = model_root
        self.run_root = run_root
        self.executable = executable
        self._runs: dict[str, subprocess.Popen] = {}
        self._lock = threading.Lock()

    def _solver(self) -> Path:
        if self.executable:
            candidate = self.executable
        elif os.environ.get("SFINCS_EXECUTABLE"):
            candidate = Path(os.environ["SFINCS_EXECUTABLE"])
        else:
            matches = list((ROOT / "docker" / "solver").rglob("sfincs.exe"))
            if len(matches) != 1:
                raise SimulationError("Set SFINCS_EXECUTABLE to the verified solver path")
            candidate = matches[0]
        if not candidate.is_file():
            raise SimulationError(f"SFINCS executable missing: {candidate}")
        return candidate

    def list_models(self) -> list[dict]:
        return [self.model_info(key) for key in MODEL_REGISTRY]

    def model_info(self, model_id: str) -> dict:
        record = MODEL_REGISTRY.get(model_id)
        if record is None:
            raise SimulationError("Unknown model ID")
        model_dir = self.model_root / model_id
        metadata = ROOT / "data" / "processed" / "module3" / (
            "smoke_model_metadata.json" if model_id == "technical_smoke_synthetic"
            else "provisional_model_metadata.json")
        return {"model_id": model_id, **record, "input_ready": (model_dir / "sfincs.inp").is_file(),
                "metadata": json.loads(metadata.read_text(encoding="utf-8")) if metadata.is_file() else None}

    def start(self, model_id: str) -> dict:
        model = self.model_info(model_id)
        if not model["runnable"]:
            raise SimulationError("Model is blocked: historical hydraulic forcing and stage are missing")
        if not model["metadata"] or model["metadata"].get("classification") != model["classification"]:
            raise SimulationError("Model provenance is missing or does not match the allowlist")
        source = self.model_root / model_id
        missing = [name for name in INPUTS if not (source / name).is_file()]
        if missing:
            raise SimulationError(f"Model inputs missing: {', '.join(missing)}")
        configuration = (source / "sfincs.inp").read_text(encoding="utf-8")
        settings = dict((key.strip(), value.strip()) for line in configuration.splitlines()
                        if "=" in line for key, value in [line.split("=", 1)])
        if any(settings.get(key) != value for key, value in {
            "tref": "20000101 000000", "tstart": "20000101 000000",
            "tstop": "20000101 010000"}.items()):
            raise SimulationError("Synthetic smoke model dates do not match verified provenance")
        solver = self._solver()
        with self._lock:
            for run_id in tuple(self._runs):
                if self._runs[run_id].poll() is None:
                    raise SimulationError("A simulation is already running")
            run_id = uuid.uuid4().hex
            run_dir = self.run_root / run_id
            run_dir.mkdir(parents=True, exist_ok=False)
            for filename in INPUTS:
                shutil.copy2(source / filename, run_dir / filename)
            stdout_path = run_dir / "solver_stdout.log"
            try:
                with stdout_path.open("w", encoding="utf-8") as stream:
                    process = subprocess.Popen([str(solver)], cwd=run_dir, stdout=stream,
                                               stderr=subprocess.STDOUT, shell=False)
            except OSError as exc:
                raise SimulationError(f"SFINCS could not start: {exc}") from exc
            manifest = {"run_id": run_id, "model_id": model_id,
                        "classification": model["classification"], "status": "running",
                        "started_utc": utc_now(), "solver": str(solver),
                        "run_directory": str(run_dir.relative_to(ROOT)).replace("\\", "/")}
            (run_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            self._runs[run_id] = process
            return manifest

    def status(self, run_id: str) -> dict:
        if not isinstance(run_id, str) or len(run_id) != 32 or any(c not in "0123456789abcdef" for c in run_id):
            raise SimulationError("Invalid run ID")
        manifest_path = self.run_root / run_id / "run_manifest.json"
        if not manifest_path.is_file():
            raise SimulationError("Unknown run ID")
        with self._lock:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            process = self._runs.get(run_id)
            if manifest["status"] == "running" and process is not None:
                code = process.poll()
                if code is not None:
                    log = (self.run_root / run_id / "sfincs.log")
                    complete = code == 0 and log.is_file() and "Simulation finished" in log.read_text(encoding="utf-8", errors="replace")
                    manifest["status"] = "complete" if complete else "failed"
                    manifest["exit_code"] = code
                    manifest["finished_utc"] = utc_now()
                    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
                    del self._runs[run_id]
            elif manifest["status"] == "running":
                run_dir = self.run_root / run_id
                log = run_dir / "sfincs.log"
                output = run_dir / "sfincs_map.nc"
                if log.is_file() and output.is_file() and "Simulation finished" in log.read_text(encoding="utf-8", errors="replace"):
                    manifest["status"] = "complete"
                    manifest["exit_code"] = None
                    manifest["recovered_after_restart"] = True
                    manifest["finished_utc"] = utc_now()
                    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
                else:
                    manifest["status"] = "unknown_after_service_restart"
            return manifest

    def result_metadata(self, run_id: str) -> dict:
        state = self.status(run_id)
        if state["status"] != "complete":
            raise SimulationError(f"Run is {state['status']}; no verified result")
        path = self.run_root / run_id / "sfincs_map.nc"
        if not path.is_file():
            raise SimulationError("Completed run has no map NetCDF")
        with xr.open_dataset(path) as ds:
            for name in ("h", "hmax", "zs", "msk"):
                if name not in ds:
                    raise SimulationError(f"Map output missing {name}")
            if "crs" not in ds or int(ds["crs"].values) != 32642:
                raise SimulationError("Map output CRS does not match model EPSG:32642")
            if "status" not in ds or float(ds["status"].values[0]) != 0:
                raise SimulationError("Solver output status is not successful")
            depth = ds["hmax"].values
            valid = np.isfinite(depth)
            if not valid.any() or np.nanmin(depth) < -1e-6 or not np.isfinite(ds["h"].values).all():
                raise SimulationError("Invalid maximum depth values")
            return {"run_id": run_id, "classification": state["classification"],
                    "crs": "EPSG:32642", "output_file": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "time_steps": int(ds.sizes.get("time", 0)), "grid_shape": list(depth.shape[-2:]),
                    "finite_depth_cells": int(valid.sum()),
                    "maximum_synthetic_depth_m": float(np.nanmax(depth)),
                    "warning": "Technical synthetic test only; not a flood hazard estimate"}
