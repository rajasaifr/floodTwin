"""Controlled baseline/weir experiments using the installed SFINCS solver.

All elevations here use the smoke model's arbitrary artificial vertical datum.
Nothing produced by this module is a Nowshera flood estimate.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import netCDF4  # noqa: F401 - load before API threads
import numpy as np
import xarray as xr

from backend.simulation.service import ROOT, SimulationError, SimulationService

SOURCE = ROOT / "models" / "sfincs" / "technical_smoke_synthetic"
SCENARIOS = ROOT / "scenarios" / "module4"
RESULTS = ROOT / "results" / "module4"
SHARED_INPUTS = ("sfincs.dep", "sfincs.msk", "sfincs.ind", "sfincs.man",
                 "sfincs.bnd", "sfincs.bzs", "sfincs.src", "sfincs.dis", "sfincs.obs")
DEFAULT_BARRIER = {
    "model_id": "technical_smoke_synthetic",
    "intervention_type": "temporary_barrier",
    "scenario_id": "synthetic_barrier",
    "crs": "EPSG:32642",
    "vertical_datum": "synthetic_arbitrary_local_0m",
    "geometry": [[775600.0, 3767060.0], [775600.0, 3767660.0]],
    "crest_elevation_m": 0.35,
    "discharge_coefficient": 0.6,
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, content: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def validate_intervention(config: dict) -> dict:
    """Validate a two-point weir on the allowlisted artificial 60 m grid."""
    if not isinstance(config, dict):
        raise SimulationError("Intervention must be a JSON object")
    if config.get("model_id") != "technical_smoke_synthetic":
        raise SimulationError("Only the synthetic technical model may run; Nowshera remains blocked")
    if config.get("intervention_type") != "temporary_barrier":
        raise SimulationError("Only temporary_barrier is supported")
    if config.get("crs") != "EPSG:32642":
        raise SimulationError("Barrier coordinates must use EPSG:32642")
    if config.get("vertical_datum") != "synthetic_arbitrary_local_0m":
        raise SimulationError("Barrier crest must use the synthetic model's arbitrary local datum")
    if config.get("scenario_id") != "synthetic_barrier":
        raise SimulationError("Only synthetic_barrier is allowlisted")
    geometry = config.get("geometry")
    if not isinstance(geometry, list) or len(geometry) != 2 or any(
        not isinstance(point, list) or len(point) != 2 for point in geometry
    ):
        raise SimulationError("geometry must contain two [easting, northing] points")
    try:
        (x1, y1), (x2, y2) = [[float(v) for v in point] for point in geometry]
        crest = float(config["crest_elevation_m"])
        coefficient = float(config["discharge_coefficient"])
    except (ValueError, TypeError, KeyError) as exc:
        raise SimulationError("Barrier coordinates, crest and coefficient must be numeric") from exc
    if not all(math.isfinite(v) for v in (x1, y1, x2, y2, crest, coefficient)):
        raise SimulationError("Barrier parameters must be finite")
    if not (0.05 <= crest <= 5.0) or not (0.05 <= coefficient <= 1.0):
        raise SimulationError("Synthetic crest must be 0.05–5 m and coefficient 0.05–1")
    if abs(x1 - x2) > 1e-6 or not (775300 <= x1 <= 775900):
        raise SimulationError("Barrier must cross the synthetic east-west flow path")
    if abs((x1 - 775000) / 60 - round((x1 - 775000) / 60)) > 1e-6:
        raise SimulationError("Barrier x must align with a 60 m grid face")
    if not (3767030 <= y1 < y2 <= 3767690) or y2 - y1 < 180:
        raise SimulationError("Barrier must span at least three active cells within the synthetic grid")
    return {**config, "geometry": [[x1, y1], [x2, y2]],
            "crest_elevation_m": crest, "discharge_coefficient": coefficient}


def create_intervention(config: dict, directory: Path) -> Path:
    validated = validate_intervention(config)
    directory.mkdir(parents=True, exist_ok=True)
    points = validated["geometry"]
    crest = validated["crest_elevation_m"]
    cd = validated["discharge_coefficient"]
    path = directory / "sfincs.weir"
    path.write_text("temporary_barrier\n2 4\n" + "".join(
        f"{x:.3f} {y:.3f} {crest:.4f} {cd:.4f}\n" for x, y in points), encoding="ascii")
    return path


def prepare_scenario_pair(config: dict, pair_root: Path) -> dict:
    validated = validate_intervention(config)
    if pair_root.exists():
        raise SimulationError("Scenario pair already exists")
    if not (SOURCE / "sfincs.inp").is_file():
        raise SimulationError("Verified synthetic source model is missing")
    for name in SHARED_INPUTS:
        if not (SOURCE / name).is_file():
            raise SimulationError(f"Synthetic source missing {name}")
    dirs = {key: pair_root / key for key in ("baseline", "barrier")}
    for directory in dirs.values():
        directory.mkdir(parents=True)
        for name in SHARED_INPUTS:
            shutil.copy2(SOURCE / name, directory / name)
        shutil.copy2(SOURCE / "sfincs.inp", directory / "sfincs.inp")
    create_intervention(validated, dirs["barrier"])
    with (dirs["barrier"] / "sfincs.inp").open("a", encoding="ascii") as stream:
        stream.write("\nweirfile = sfincs.weir\n")
    hashes = {name: _hash(dirs["baseline"] / name) for name in SHARED_INPUTS}
    if any(_hash(dirs["barrier"] / name) != digest for name, digest in hashes.items()):
        raise SimulationError("Shared scenario input hashes differ")
    record = {"classification": "synthetic_counterfactual_only", "created_utc": _now(),
              "config": validated, "shared_input_sha256": hashes,
              "simulated_duration_seconds": 3600,
              "scenario_input_sha256": {key: {p.name: _hash(p) for p in sorted(directory.glob("sfincs.*"))
                                                  if p.is_file()} for key, directory in dirs.items()},
              "only_intentional_difference": "sfincs.inp weirfile entry and sfincs.weir"}
    _write_json(pair_root / "scenario_pair.json", record)
    return record


def _run_one(source: Path, output: Path, solver: Path) -> dict:
    output.mkdir(parents=True, exist_ok=False)
    for path in source.glob("sfincs.*"):
        shutil.copy2(path, output / path.name)
    started = _now()
    try:
        with (output / "solver_stdout.log").open("w", encoding="utf-8") as stream:
            proc = subprocess.run([str(solver)], cwd=output, stdin=subprocess.DEVNULL,
                                  stdout=stream, stderr=subprocess.STDOUT, shell=False, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SimulationError(f"SFINCS failed to start or timed out: {exc}") from exc
    log = output / "sfincs.log"
    map_file = output / "sfincs_map.nc"
    history = output / "sfincs_his.nc"
    log_text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
    if proc.returncode or "Simulation finished" not in log_text or not map_file.is_file() or not history.is_file():
        raise SimulationError(f"SFINCS run failed: exit={proc.returncode}; see {output / 'solver_stdout.log'}")
    with xr.open_dataset(map_file) as ds, xr.open_dataset(history) as his:
        if int(ds["crs"].item()) != 32642 or int(ds["status"].values[0]) != 0 or int(his["status"].values[0]) != 0:
            raise SimulationError("Solver NetCDF CRS or status is invalid")
        if not np.isfinite(ds["h"].values).all() or np.nanmin(ds["hmax"].values) < -1e-6:
            raise SimulationError("Solver depth output has invalid numeric values")
        stats = {"map_time_steps": int(ds.sizes["time"]), "history_time_steps": int(his.sizes["time"]),
                 "maximum_depth_m": float(np.nanmax(ds["hmax"].values)),
                 "solver_revision": ds.attrs.get("Build-Revision", "unreported")}
    return {"started_utc": started, "finished_utc": _now(), "exit_code": proc.returncode,
            "map_sha256": _hash(map_file), "log_warnings": [line.strip() for line in log_text.splitlines()
                                                     if "warning" in line.lower()], **stats}


def compare_flood_outputs(baseline: Path, barrier: Path, *, threshold_m: float = 0.05) -> tuple[dict, dict]:
    if not math.isfinite(threshold_m) or threshold_m <= 0:
        raise SimulationError("Flood threshold must be a positive finite depth")
    with xr.open_dataset(baseline / "sfincs_map.nc") as base, xr.open_dataset(barrier / "sfincs_map.nc") as changed:
        if base.sizes.get("m") != changed.sizes.get("m") or base.sizes.get("n") != changed.sizes.get("n"):
            raise SimulationError("Scenario grids differ")
        for name in ("x", "y", "msk", "zb", "time"):
            if name not in base or name not in changed or not np.array_equal(base[name].values, changed[name].values):
                raise SimulationError(f"Scenario alignment differs: {name}")
        if int(base["crs"].item()) != 32642 or int(changed["crs"].item()) != 32642:
            raise SimulationError("Scenario CRS differs")
        # SFINCS leaves hmax missing in cells shallower than huthresh even when
        # map h contains small finite depths. Recover those from the time series.
        b = np.where(np.isfinite(base["hmax"].values[0]), base["hmax"].values[0],
                     np.max(base["h"].values, axis=0)).astype(float)
        w = np.where(np.isfinite(changed["hmax"].values[0]), changed["hmax"].values[0],
                     np.max(changed["h"].values, axis=0)).astype(float)
        valid = (base["msk"].values == 1) & np.isfinite(b) & np.isfinite(w)
        delta = np.where(valid, w - b, np.nan)
        # A 1 cm display/summary tolerance limits overinterpretation of tiny changes.
        tolerance = 0.01
        cell_area = 60.0 * 60.0
        wet_base = valid & (b >= threshold_m)
        wet_barrier = valid & (w >= threshold_m)
        base_time = base["h"].values.astype(float)
        barrier_time = changed["h"].values.astype(float)
        temporal = []
        for index, timestamp in enumerate(base["time"].values):
            depth_change = np.where(valid, barrier_time[index] - base_time[index], np.nan)
            temporal.append({
                "time_utc": np.datetime_as_string(timestamp, unit="s") + "Z",
                "baseline_flood_area_m2": float(np.count_nonzero(valid & (base_time[index] >= threshold_m)) * cell_area),
                "barrier_flood_area_m2": float(np.count_nonzero(valid & (barrier_time[index] >= threshold_m)) * cell_area),
                "maximum_absolute_depth_difference_m": float(np.nanmax(np.abs(depth_change))),
            })
        summary = {"classification": "synthetic_counterfactual_only", "crs": "EPSG:32642",
                   "threshold_m": threshold_m, "change_tolerance_m": tolerance,
                   "cell_area_m2": cell_area, "active_comparison_cells": int(valid.sum()),
                   "baseline_flood_area_m2": float(wet_base.sum() * cell_area),
                   "barrier_flood_area_m2": float(wet_barrier.sum() * cell_area),
                   "flood_area_change_m2": float((wet_barrier.sum() - wet_base.sum()) * cell_area),
                   "decreased_depth_area_m2": float(np.count_nonzero(delta < -tolerance) * cell_area),
                   "increased_depth_area_m2": float(np.count_nonzero(delta > tolerance) * cell_area),
                   "maximum_depth_decrease_m": float(max(0, -np.nanmin(delta))),
                   "maximum_depth_increase_m": float(max(0, np.nanmax(delta))),
                   "maximum_absolute_difference_m": float(np.nanmax(np.abs(delta))),
                   "time_steps": int(base.sizes["time"]), "temporal_comparison": temporal,
                   "warning": "Artificial terrain and forcing; no Nowshera flood-risk inference"}
        arrays = {"baseline_hmax": b, "barrier_hmax": w, "difference": delta,
                  "baseline_h": base_time,
                  "barrier_h": barrier_time,
                  "times": base["time"].values, "valid": valid,
                  "x": base["x"].values, "y": base["y"].values}
        return summary, arrays


class InterventionService:
    def __init__(self, scenario_root: Path = SCENARIOS, result_root: Path = RESULTS,
                 solver: Path | None = None):
        self.scenario_root = scenario_root
        self.result_root = result_root
        self.solver = solver
        self._lock = threading.Lock()

    def run(self, config: dict) -> dict:
        validated = validate_intervention(config)
        solver = self.solver or SimulationService()._solver()
        if not Path(solver).is_file():
            raise SimulationError("SFINCS executable is unavailable")
        if not self._lock.acquire(blocking=False):
            raise SimulationError("An intervention experiment is already running")
        try:
            job_id = uuid.uuid4().hex
            scenario = self.scenario_root / job_id
            output = self.result_root / job_id
            output.mkdir(parents=True, exist_ok=False)
            manifest = {"job_id": job_id, "classification": "synthetic_counterfactual_only",
                        "status": "running", "started_utc": _now(), "solver": str(solver),
                        "simulated_duration_seconds": 3600,
                        "scenario_pair": str(scenario.relative_to(ROOT)).replace("\\", "/")
                        if scenario.is_relative_to(ROOT) else str(scenario)}
            _write_json(output / "manifest.json", manifest)
            try:
                pair = prepare_scenario_pair(validated, scenario)
                runs = {}
                for key in ("baseline", "barrier"):
                    runs[key] = _run_one(scenario / key, output / key, Path(solver))
                summary, _ = compare_flood_outputs(output / "baseline", output / "barrier")
                if summary["maximum_absolute_difference_m"] <= 0.01:
                    raise SimulationError("Barrier did not produce a measurable >1 cm depth difference")
                if "structure u/v points found" not in (output / "barrier" / "sfincs.log").read_text(errors="replace"):
                    raise SimulationError("Solver did not confirm snapped weir structure points")
                _write_json(output / "comparison" / "summary.json", summary)
                manifest.update(status="complete", finished_utc=_now(), runs=runs,
                                shared_input_sha256=pair["shared_input_sha256"])
            except Exception as exc:
                manifest.update(status="failed", finished_utc=_now(), error=str(exc))
                _write_json(output / "manifest.json", manifest)
                if isinstance(exc, SimulationError):
                    raise
                raise SimulationError(f"Intervention experiment failed: {exc}") from exc
            _write_json(output / "manifest.json", manifest)
            return manifest
        finally:
            self._lock.release()

    def status(self, job_id: str) -> dict:
        if len(job_id) != 32 or any(c not in "0123456789abcdef" for c in job_id):
            raise SimulationError("Invalid intervention job ID")
        path = self.result_root / job_id / "manifest.json"
        if not path.is_file():
            raise SimulationError("Unknown intervention job ID")
        return json.loads(path.read_text(encoding="utf-8"))

    def comparison(self, job_id: str) -> dict:
        manifest = self.status(job_id)
        if manifest["status"] != "complete":
            raise SimulationError("Experiment is not complete")
        path = self.result_root / job_id / "comparison" / "summary.json"
        return json.loads(path.read_text(encoding="utf-8"))
