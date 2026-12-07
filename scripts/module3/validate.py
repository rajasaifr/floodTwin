"""Validate Module 3 inputs, synthetic solver run and scientific status."""
from __future__ import annotations

import json
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
import xarray as xr
from hydromt_sfincs import SfincsModel

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed" / "module3"
MODELS = ROOT / "models" / "sfincs"
RESULTS = ROOT / "results" / "module3"
failures = 0


def report(status: str, item: str, detail: str = "") -> None:
    global failures
    print(f"{status:7} {item}" + (f" - {detail}" if detail else ""))
    failures += status == "FAIL"


def required(path: Path, minimum: int = 1) -> bool:
    return path.is_file() and path.stat().st_size >= minimum


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def inspect_model(name: str, expected_active: int, expected_boundary: int) -> None:
    root = MODELS / name
    basics = ("sfincs.inp", "sfincs.dep", "sfincs.msk", "sfincs.ind", "sfincs.man")
    files_ok = all(required(root / filename) for filename in basics)
    report("PASS" if files_ok else "FAIL", f"{name} binary input completeness")
    if not files_ok:
        return
    model = SfincsModel(root=str(root), mode="r", write_gis=False)
    # Read only binary grid here: installed HydroMT 0.10.1 uses a Pandas
    # read_csv argument removed in this environment when parsing ASCII forcing.
    model.read_config()
    model.read_grid()
    mask = model.grid["msk"].values
    active = mask > 0
    dep = model.grid["dep"].values
    manning = model.grid["manning"].values
    report("PASS" if model.crs.to_epsg() == 32642 and model.config["dx"] == model.config["dy"] == 60 else "FAIL",
           f"{name} CRS and 60 m grid")
    report("PASS" if np.count_nonzero(mask == 1) == expected_active and
           np.count_nonzero(mask == 2) == expected_boundary else "FAIL",
           f"{name} active/boundary mask", f"active={np.count_nonzero(mask == 1)}, boundary={np.count_nonzero(mask == 2)}")
    report("PASS" if np.isfinite(dep[active]).all() and np.nanmin(dep[active]) > -100 and
           np.nanmax(dep[active]) < 8000 else "FAIL", f"{name} finite elevation")
    report("PASS" if np.allclose(manning[active], 0.04, atol=1e-6) else "FAIL",
           f"{name} uniform uncalibrated roughness")


def main() -> int:
    with rasterio.open(ROOT / "data" / "processed" / "module2" / "elevation_epsg32642_30m.tif") as src:
        report("PASS" if src.crs.to_epsg() == 32642 and src.res == (30, 30) else "FAIL",
               "Module 2 DEM source CRS/resolution")
    domain = gpd.read_file(ROOT / "data" / "processed" / "module2" / "proposed_computational_domain.geojson")
    focus = gpd.read_file(ROOT / "data" / "study_area.geojson")
    report("PASS" if domain.geometry.iloc[0].contains(focus.geometry.iloc[0]) else "FAIL",
           "Provisional domain contains unchanged focus")
    points = gpd.read_file(ROOT / "data" / "processed" / "module2" / "provisional_boundary_candidates.geojson")
    river = gpd.read_file(ROOT / "data" / "processed" / "module2" / "kabul_river_centerline_epsg32642.geojson")
    metric_points = points.to_crs(32642)
    report("PASS" if len(points) == 2 and all(river.geometry.iloc[0].distance(p) < 1 for p in metric_points.geometry)
           and not points["is_gauge"].any() else "FAIL", "Boundary candidates on mapped river and not gauges")
    full = read_json(DATA / "provisional_model_metadata.json")
    smoke = read_json(DATA / "smoke_model_metadata.json")
    report("PASS" if full["grid_comparison"]["30m"]["grid_cells"] == 131325 and
           full["grid_comparison"]["60m"]["grid_cells"] == 33015 else "FAIL",
           "30 m/60 m grid-size comparison")
    inspect_model("nowshera_provisional_60m", 31132, 0)
    inspect_model("technical_smoke_synthetic", 228, 12)
    report("PASS" if full["classification"] == "unforced_geographic_template_not_a_simulation" and
           not any((MODELS / "nowshera_provisional_60m" / name).exists() for name in
                   ("sfincs.bzs", "sfincs.dis", "sfincs_map.nc")) else "FAIL",
           "Historical template has no invented forcing or output")
    smoke_root = MODELS / "technical_smoke_synthetic"
    files = ["sfincs.bnd", "sfincs.bzs", "sfincs.src", "sfincs.dis", "sfincs.obs"]
    report("PASS" if all(required(smoke_root / name) for name in files) else "FAIL",
           "Synthetic boundary, discharge and observation files")
    for name, expected in (("sfincs.bzs", [[0, .1], [1800, .2], [3600, .1]]),
                           ("sfincs.dis", [[0, 2], [1800, 4], [3600, 2]])):
        series = np.loadtxt(smoke_root / name)
        report("PASS" if np.allclose(series, expected) and np.all(np.diff(series[:, 0]) > 0) else "FAIL",
               f"{name} units/times reproduce synthetic provenance")
    report("PASS" if smoke["classification"] == "synthetic_technical_test_only" and
           smoke["bed"].startswith("synthetic") else "FAIL", "Arbitrary smoke vertical reference isolated")
    hydraulic = read_json(DATA / "hydraulic_source_inventory.json")
    report("PASS" if hydraulic["continuous_upstream_discharge"] == "missing" and
           hydraulic["downstream_stage"] == "missing" and
           hydraulic["observed_stage_with_datum"] == "missing" else "FAIL",
           "Hydraulic boundary evidence status")
    modeled_csv = DATA / "glofas_modeled_daily_context.csv"
    report("PASS" if required(modeled_csv, 200) else "FAIL", "Modeled GloFAS context cached separately")
    summary_file = RESULTS / "technical_smoke_verification.json"
    report("PASS" if required(summary_file, 200) else "FAIL", "Controlled smoke run summary")
    if summary_file.is_file():
        summary = read_json(summary_file)
        run_dir = ROOT / summary["run_directory"]
        netcdf = run_dir / "sfincs_map.nc"
        history = run_dir / "sfincs_his.nc"
        log_file = run_dir / "sfincs.log"
        report("PASS" if all(required(path, 100) for path in (netcdf, history, log_file)) else "FAIL",
               "SFINCS run output files")
        if netcdf.is_file() and history.is_file():
            with xr.open_dataset(netcdf) as ds, xr.open_dataset(history) as his:
                values = ds["h"].values
                report("PASS" if ds.sizes["time"] == 7 and his.sizes["time"] == 13 and
                       float(ds["status"].values[0]) == 0 else "FAIL",
                       "Solver finished and output time coordinates complete")
                report("PASS" if np.isfinite(values).all() and 0 <= np.nanmin(values) and
                       np.nanmax(values) < 1 and np.isfinite(his["point_h"].values).all() else "FAIL",
                       "Synthetic numerical results finite and stable")
        if log_file.is_file():
            log = log_file.read_text(encoding="utf-8", errors="replace")
            report("PASS" if all(term in log for term in ("reading water level boundaries", "reading discharges",
                                                         "Simulation finished", "v2.4.0 Galibier")) and
                   not re.search(r"(instability|nan|error)", log, re.IGNORECASE) else "FAIL",
                   "SFINCS version, forcing interpretation and solver completion")
    report("BLOCKED", "Historical or exploratory August 2025 run", "no continuous inflow, downstream stage/datum or bed survey")
    report("BLOCKED", "UNOSAT skill metrics", "synthetic smoke results cannot be compared to 2025 observations")
    report("BLOCKED", "Mass-conservation closure", "no complete flux/volume budget available from technical run")
    document_names = ("MODULE3_SFINCS_SETUP.md", "MODULE3_HYDRAULIC_BOUNDARIES.md",
                      "MODULE3_SIMULATION_RESULTS.md", "MODULE3_VALIDATION.md")
    for name in document_names:
        path = ROOT / "docs" / name
        report("PASS" if required(path, 500) else "FAIL", f"Documentation {name}")
        if path.is_file():
            local_targets = [target.split("#", 1)[0] for target in re.findall(r"\[[^]]+\]\(([^)]+)\)",
                                                                          path.read_text(encoding="utf-8"))
                             if not target.startswith(("https://", "http://"))]
            missing = [target for target in local_targets if target and not (path.parent / target).exists()]
            report("FAIL" if missing else "PASS", f"Documentation {name} local links",
                   ", ".join(missing) if missing else f"{len(local_targets)} checked")
    for name in ("README.md", "docs/ROADMAP.md"):
        path = ROOT / name
        report("PASS" if "Module 3" in path.read_text(encoding="utf-8") else "FAIL",
               f"{name} Module 3 status")
    print(f"Module 3 validation: {failures} FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
