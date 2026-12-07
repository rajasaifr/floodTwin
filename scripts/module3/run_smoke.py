"""Run the allowlisted synthetic SFINCS model and verify numerical outputs."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.simulation.service import SimulationService  # noqa: E402


def main() -> None:
    service = SimulationService()
    state = service.start("technical_smoke_synthetic")
    run_id = state["run_id"]
    deadline = time.monotonic() + 40
    while state["status"] == "running" and time.monotonic() < deadline:
        time.sleep(0.1)
        state = service.status(run_id)
    if state["status"] != "complete":
        raise RuntimeError(f"SFINCS synthetic smoke run did not complete: {state}")
    result = service.result_metadata(run_id)
    run_dir = ROOT / state["run_directory"]
    log = (run_dir / "sfincs.log").read_text(encoding="utf-8", errors="replace")
    required_log = ("Build-Revision:", "reading water level boundaries", "reading discharges",
                    "Simulation finished", "Average time step (s)")
    if not all(item.lower() in log.lower() for item in required_log):
        raise RuntimeError("Solver did not confirm boundary/discharge input and completion")
    if re.search(r"(instability|nan|error|stopdepth exceeded)", log, re.IGNORECASE):
        raise RuntimeError("SFINCS log contains a numerical error")
    with xr.open_dataset(run_dir / "sfincs_map.nc") as ds:
        if ds.sizes.get("time") != 7 or ds.sizes.get("timemax") != 1:
            raise RuntimeError("Unexpected map time steps")
        if not (ds.time.values[0] == np.datetime64("2000-01-01T00:00:00") and
                ds.time.values[-1] == np.datetime64("2000-01-01T01:00:00")):
            raise RuntimeError("Map output does not cover complete synthetic event")
        if ds["h"].attrs.get("units") != "m" or ds["msk"].shape != (12, 20):
            raise RuntimeError("Map output units or dimensions invalid")
        mask = ds["msk"].values
        if np.count_nonzero(mask == 1) != 228 or np.count_nonzero(mask == 2) != 12:
            raise RuntimeError("Solver interpreted unexpected mask cells")
        depth = ds["h"].values
        if not np.isfinite(depth).all() or np.min(depth) < -1e-6 or np.max(depth) > 1:
            raise RuntimeError("Synthetic depth invalid or unstable")
        status = float(ds["status"].values[0])
        if status != 0:
            raise RuntimeError(f"Solver reported nonzero output status {status}")
        runtime = float(ds["total_runtime"].values[0])
    with xr.open_dataset(run_dir / "sfincs_his.nc") as history:
        if history.sizes.get("time") != 13 or not np.isfinite(history["point_h"].values).all():
            raise RuntimeError("Point-history output invalid")
    checks = {"input_files": "PASS", "solver_exit": "PASS", "waterlevel_input_read": "PASS",
              "discharge_input_read": "PASS", "complete_time_coverage": "PASS", "netcdf_map": "PASS",
              "netcdf_history": "PASS", "mask_cells": "PASS", "numeric_stability": "PASS",
              "conservation_closure": "BLOCKED: no complete flux/volume budget output configured"}
    revision = next((line.split("Build-Revision:", 1)[1].strip() for line in log.splitlines()
                     if "Build-Revision:" in line), None)
    if not revision:
        raise RuntimeError("Solver revision missing from log")
    summary = {"run_id": run_id, "classification": "synthetic_technical_test_only",
               "model_id": "technical_smoke_synthetic", "solver_revision": revision,
               "solver_exit_code": state["exit_code"], "solver_runtime_seconds": runtime,
               "grid_cells": 240, "active_cells": 228, "waterlevel_boundary_cells": 12,
               "map_time_steps": 7, "history_time_steps": 13,
               "maximum_synthetic_depth_m": result["maximum_synthetic_depth_m"],
               "map_sha256": hashlib.sha256((run_dir / "sfincs_map.nc").read_bytes()).hexdigest(),
               "checks": checks,
               "disclaimer": "Artificial bed, discharge, water level and year 2000 time. No historical or forecast flood result.",
               "run_directory": state["run_directory"]}
    output = ROOT / "results" / "module3" / "technical_smoke_verification.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"PASS SFINCS synthetic smoke run {run_id}: 7 map times, 13 history times, max synthetic depth {result['maximum_synthetic_depth_m']:.4f} m")
    print("BLOCKED conservation closure: full flux/volume diagnostics unavailable")


if __name__ == "__main__":
    main()
