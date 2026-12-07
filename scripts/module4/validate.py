"""Verify the latest synthetic intervention experiment and report scientific gates."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import rasterio
import xarray as xr
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.simulation.interventions.service import (  # noqa: E402
    RESULTS, SCENARIOS, SHARED_INPUTS, compare_flood_outputs,
)


def main() -> None:
    failures = []

    def report(status: str, label: str, detail: str = "") -> None:
        print(f"{status:7} {label}" + (f" — {detail}" if detail else ""))
        if status == "FAIL":
            failures.append(label)

    try:
        job_id = json.loads((RESULTS / "latest_job.json").read_text(encoding="utf-8"))["job_id"]
        result = RESULTS / job_id
        scenario = SCENARIOS / job_id
        manifest = json.loads((result / "manifest.json").read_text(encoding="utf-8"))
        pair = json.loads((scenario / "scenario_pair.json").read_text(encoding="utf-8"))
        assert manifest["status"] == "complete" and manifest["classification"] == "synthetic_counterfactual_only"
        report("PASS", "Paired synthetic run manifest", job_id)
        assert pair["simulated_duration_seconds"] == manifest["simulated_duration_seconds"] == 3600
        report("PASS", "Identical one-hour simulation period")
        for name in SHARED_INPUTS:
            digest = hashlib.sha256((scenario / "baseline" / name).read_bytes()).hexdigest()
            assert digest == pair["shared_input_sha256"][name]
            assert digest == hashlib.sha256((scenario / "barrier" / name).read_bytes()).hexdigest()
        baseline_inp = (scenario / "baseline" / "sfincs.inp").read_text(encoding="ascii").strip()
        barrier_inp = (scenario / "barrier" / "sfincs.inp").read_text(encoding="ascii")
        assert barrier_inp.replace("weirfile = sfincs.weir", "").strip() == baseline_inp
        assert not (scenario / "baseline" / "sfincs.weir").exists()
        assert (scenario / "barrier" / "sfincs.weir").is_file()
        report("PASS", "Only weirfile entry and weir geometry differ")
        for key in ("baseline", "barrier"):
            run = manifest["runs"][key]
            assert run["exit_code"] == 0 and run["map_time_steps"] == 7 and run["history_time_steps"] == 13
            assert run["solver_revision"] == "$Rev: v2.4.0 Galibier Release"
            assert run["map_sha256"] == hashlib.sha256((result / key / "sfincs_map.nc").read_bytes()).hexdigest()
            assert not run["log_warnings"]
            assert "Simulation finished" in (result / key / "sfincs.log").read_text(errors="replace")
        report("PASS", "Official solver completed both runs with checked NetCDF")
        log = (result / "barrier" / "sfincs.log").read_text(errors="replace")
        assert "10 structure u/v points found" in log
        report("PASS", "Weir snapped to 10 grid faces")
        summary, arrays = compare_flood_outputs(result / "baseline", result / "barrier")
        saved = json.loads((result / "comparison" / "summary.json").read_text(encoding="utf-8"))
        assert saved == summary and summary["active_comparison_cells"] == 228
        assert summary["maximum_absolute_difference_m"] > 0.01
        assert summary["decreased_depth_area_m2"] > 0 and summary["increased_depth_area_m2"] > 0
        report("PASS", "Aligned grids/times and bidirectional depth redistribution")
        for name, key in (("baseline_max_depth.tif", "baseline_hmax"),
                          ("barrier_max_depth.tif", "barrier_hmax"),
                          ("barrier_minus_baseline_depth.tif", "difference")):
            with rasterio.open(result / "comparison" / name) as ds:
                assert ds.crs.to_epsg() == 32642 and ds.res == (60, 60)
                expected = np.flipud(np.where(arrays["valid"], arrays[key], -9999.0).astype("float32"))
                assert np.array_equal(ds.read(1), expected)
        report("PASS", "GeoTIFF depth/difference pixels match solver output")
        figures = result / "figures"
        for name in ("baseline_max_depth.png", "barrier_max_depth.png",
                     "maximum_depth_difference.png", "time_comparison.png"):
            with Image.open(figures / name) as image:
                image.verify()
        with Image.open(figures / "flood_evolution.gif") as gif:
            assert gif.n_frames == 7
        report("PASS", "Four figures and seven-frame animation decode")
        assert not (ROOT / "models" / "sfincs" / "nowshera_provisional_60m" / "sfincs.dis").exists()
        report("PASS", "Nowshera template remains unforced")
        for path in (ROOT / "README.md", ROOT / "docs" / "ROADMAP.md",
                     *(ROOT / "docs").glob("MODULE4_*.md")):
            for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if not target.startswith(("http://", "https://")):
                    assert (path.parent / target.split("#", 1)[0]).exists(), f"Broken link: {path}: {target}"
        report("PASS", "README, roadmap and Module 4 local document links")
    except Exception as exc:
        report("FAIL", "Module 4 artifact integrity", str(exc))
    report("BLOCKED", "Historical protection effect", "missing observed boundaries, bed and structure survey")
    report("BLOCKED", "Mass-conservation closure", "no full flux/storage budget in this experiment")
    report("BLOCKED", "Resolution/parameter sensitivity", "one grid and one illustrative crest tested")
    print(f"Module 4 validation: {len(failures)} FAIL")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
