"""Report Module 0 setup status without downloading or modifying anything."""

from __future__ import annotations

import importlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
failures = 0


def report(status: str, subject: str, detail: str = "") -> None:
    global failures
    print(f"{status:4} {subject}" + (f" - {detail}" if detail else ""))
    failures += status == "FAIL"


def run(*args: str) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=90, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        report("FAIL", "Command " + args[0], str(exc))
        return None


def main() -> int:
    if sys.version_info[:2] == (3, 11):
        report("PASS", "Python", sys.version.split()[0])
    else:
        report("FAIL", "Python", f"found {sys.version.split()[0]}; create and activate `conda env create -f environment.yml`")

    packages = {
        "numpy": "NumPy", "pandas": "Pandas", "scipy": "SciPy",
        "matplotlib": "Matplotlib", "xarray": "Xarray", "netCDF4": "NetCDF4",
        "rasterio": "Rasterio", "rioxarray": "Rioxarray",
        "geopandas": "GeoPandas", "shapely": "Shapely", "pyproj": "PyProj",
        "torch": "PyTorch", "torchvision": "Torchvision",
        "huggingface_hub": "Hugging Face Hub", "osmnx": "OSMnx",
        "networkx": "NetworkX", "ortools": "OR-Tools", "fastapi": "FastAPI",
        "uvicorn": "Uvicorn", "openai": "OpenAI", "pydantic": "Pydantic",
        "requests": "Requests", "pytest": "Pytest", "httpx": "HTTPX",
    }
    for module, label in packages.items():
        if module == "ortools" and sys.platform == "win32":
            # The PyPI OR-Tools wheel and conda-forge PyTorch bundle different
            # abseil DLLs. Test the solver in a clean worker process.
            probe = run(sys.executable, "-c", "import ortools; print(ortools.__version__)")
            report(
                "PASS" if probe and probe.returncode == 0 else "FAIL",
                label,
                f"{probe.stdout.strip()} (isolated process)" if probe and probe.returncode == 0 else (probe.stderr.strip() if probe else "import check failed"),
            )
            continue
        try:
            imported = importlib.import_module(module)
            report("PASS", label, str(getattr(imported, "__version__", "imported")))
        except Exception as exc:  # compiled library failures also matter
            report("FAIL", label, f"{type(exc).__name__}: {exc}; install with `conda env create -f environment.yml`")

    local_conda = Path.home() / "Miniforge3" / "Scripts" / "conda.exe"
    conda = shutil.which("conda") or shutil.which("mamba") or (str(local_conda) if local_conda.is_file() else None)
    if conda:
        version = run(conda, "--version")
        report("PASS" if version and version.returncode == 0 else "FAIL", "Conda/Mamba", version.stdout.strip() if version and version.returncode == 0 else "version command failed")
    else:
        report("FAIL", "Conda/Mamba", "install Miniforge from https://github.com/conda-forge/miniforge")
    if conda:
        result = run(conda, "env", "list", "--json")
        if result and result.returncode == 0:
            import json

            try:
                envs = json.loads(result.stdout).get("envs", [])
                found = any(Path(path).name.lower() == "hydromt-sfincs" for path in envs)
            except (ValueError, TypeError) as exc:
                report("FAIL", "HydroMT environment", f"invalid environment listing: {exc}")
            else:
                if found:
                    probe = run(conda, "run", "-n", "hydromt-sfincs", "python", "-c", "import hydromt, hydromt_sfincs; print(hydromt.__version__, hydromt_sfincs.__version__)")
                    report("PASS" if probe and probe.returncode == 0 else "FAIL", "HydroMT environment", probe.stdout.strip() if probe and probe.returncode == 0 else (probe.stderr.strip() if probe else "import check failed"))
                else:
                    report("FAIL", "HydroMT environment", "create with `conda env create -f environment.hydromt-sfincs.yml`")
        elif result:
            report("FAIL", "HydroMT environment", result.stderr.strip())
    else:
        report("FAIL", "HydroMT environment", "Conda/Mamba missing; install Miniforge and create environment.hydromt-sfincs.yml")

    configured_executable = os.getenv("SFINCS_EXECUTABLE", "")
    bundled_executables = list((ROOT / "docker" / "solver").rglob("sfincs.exe"))
    executable = (
        configured_executable
        if configured_executable and Path(configured_executable).is_file()
        else shutil.which("sfincs") or (str(bundled_executables[0]) if len(bundled_executables) == 1 else None)
    )
    if executable:
        report("PASS", "SFINCS executable", executable)
        try:
            with tempfile.TemporaryDirectory(prefix="floodtwin-sfincs-") as working_dir:
                startup = subprocess.run(
                    [executable], cwd=working_dir, capture_output=True,
                    text=True, timeout=30, check=False,
                )
            output = startup.stdout + startup.stderr
            revision = next((line.strip() for line in output.splitlines() if line.strip().startswith("Build-Revision:")), "")
            expected_missing_input = startup.returncode == 2 and 'sfincs.inp" not found' in output
            started = bool(revision) and (startup.returncode == 0 or expected_missing_input)
            report(
                "PASS" if started else "FAIL", "SFINCS startup",
                f"{revision}; no model input (expected exit 2)" if expected_missing_input else f"exit {startup.returncode}; {revision or output[-300:]}",
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            report("FAIL", "SFINCS startup", str(exc))
    else:
        image = os.getenv("SFINCS_DOCKER_IMAGE", "deltares/sfincs-cpu:sfincs-v2.2.0-col-dEze-Release")
        if shutil.which("docker"):
            result = run("docker", "image", "inspect", image)
            report("PASS" if result and result.returncode == 0 else "FAIL", "SFINCS Docker image", image if result and result.returncode == 0 else f"pull with `docker pull {image}`")
        else:
            report("FAIL", "SFINCS", "no executable or Docker; see docs/SETUP.md")

    dirs = ["config", "data/raw", "data/processed", "data/terrain", "data/satellite", "data/weather", "data/roads", "data/reference", "models", "backend/api", "backend/simulation", "backend/satellite", "backend/impact", "backend/routing", "backend/optimization", "backend/commander", "backend/verification", "backend/tests", "frontend", "scenarios/baseline", "scenarios/heavy_rain", "scenarios/extreme_rain", "scenarios/intervention", "results", "scripts", "docker", "docs"]
    absent = [name for name in dirs if not (ROOT / name).is_dir()]
    report("FAIL" if absent else "PASS", "Required directories", ", ".join(absent) if absent else f"{len(dirs)} present")

    names = ["OPENAI_API_KEY", "EARTH_ENGINE_PROJECT_ID", "BACKEND_URL", "VITE_BACKEND_URL", "STUDY_AREA_PATH", "SFINCS_EXECUTABLE", "SFINCS_DOCKER_IMAGE", "DATA_DIR", "RESULTS_DIR"]
    example = (ROOT / ".env.example").read_text(encoding="utf-8") if (ROOT / ".env.example").exists() else ""
    missing = [name for name in names if not any(line.startswith(name + "=") for line in example.splitlines())]
    report("FAIL" if missing else "PASS", "Environment variable names", ", ".join(missing) if missing else "all documented in .env.example")
    unset = [name for name in names if not os.getenv(name)]
    if unset:
        report("SKIP", "Runtime environment values", f"unset: {', '.join(unset)}; optional for Module 0")
    else:
        report("PASS", "Runtime environment values", "all set")

    try:
        from fastapi.testclient import TestClient
        from backend.api.main import app

        response = TestClient(app).get("/health")
        expected = {"status": "ok", "project": "FloodTwin", "module": 0}
        report("PASS" if response.status_code == 200 and response.json() == expected else "FAIL", "Backend health", f"HTTP {response.status_code}: {response.text}")
    except Exception as exc:
        report("FAIL", "Backend application", f"{type(exc).__name__}: {exc}; activate floodtwin environment")

    frontend = ROOT / "frontend"
    npm = shutil.which("npm")
    if not npm or not (frontend / "package-lock.json").is_file():
        report("FAIL", "Frontend installation", "Node/npm or package-lock.json missing")
    else:
        installed = run(npm, "ls", "--depth=0", "--prefix", str(frontend))
        report(
            "PASS" if installed and installed.returncode == 0 else "FAIL",
            "Frontend installation",
            "npm dependencies resolved" if installed and installed.returncode == 0 else "run `cd frontend; npm ci`",
        )

    print(f"\n{failures} failed check(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
