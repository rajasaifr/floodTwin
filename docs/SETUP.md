# Windows setup (PowerShell)

Verified on 2026-10-19: Windows PowerShell, Node.js 20.3.0, npm 9.6.7, and user-level Miniforge at `C:\Users\ALI\Miniforge3` with Conda 26.7.2. Docker is absent. The `floodtwin` Conda environment uses Python 3.11.17. The official Windows SFINCS v2.4.0 executable is stored under `docker/solver` and starts successfully.

## Install prerequisites

Miniforge is installed for this user without adding it to system PATH or changing the default Python. Open **Miniforge Prompt** for `conda activate`, or invoke its executable from any PowerShell terminal as shown below. The official [Miniforge installer](https://github.com/conda-forge/miniforge) is only needed on another machine. Docker Desktop is not installed; FloodTwin uses the Windows SFINCS executable.

## Main Python environment

From the repository root:

```powershell
conda env create -f environment.yml
conda activate floodtwin
python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
python scripts/check_environment.py
```

Expected health JSON: `{"status":"ok","project":"FloodTwin","module":0}`. The environment file specifies compatible resolution through conda-forge; retain a platform-specific lockfile after a successful solve if exact transitive reproducibility is needed.

The environments are already installed on this host. The following invocation was tested in ordinary PowerShell without changing shell configuration:

```powershell
& "$env:USERPROFILE\Miniforge3\Scripts\conda.exe" run -n floodtwin --no-capture-output python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

Verified main environment versions: Python 3.11.17, NumPy 2.4.6, Pandas 3.0.6, SciPy 1.17.1, Rasterio 1.4.4, GeoPandas 1.2.0, Shapely 2.2.0, PyProj 3.7.2, Xarray 2026.9.0, Rioxarray 0.19.0, PyTorch 2.14.1, OSMnx 2.1.1, NetworkX 3.6.1, OR-Tools 9.15.6755, FastAPI 0.146.0, and OpenAI SDK 3.35.1.

Google's [Windows installation guide](https://developers.google.com/optimization/install/python/pkg_windows) recommends pip for OR-Tools. The `win-64` conda-forge solve could not find `ortools`, so `environment.yml` installs its official wheel with pip. On this machine PyTorch from conda-forge and the OR-Tools wheel load incompatible `abseil_dll.dll` versions in one Windows process. Each imports and runs separately; the checker verifies OR-Tools in a fresh worker process. Future satellite and optimization workers must remain separate unless this DLL conflict is resolved. The project does not yet call either package from the backend.

## Separate HydroMT-SFINCS environment

```powershell
conda env create -f environment.hydromt-sfincs.yml
conda activate hydromt-sfincs
python -c "import hydromt, hydromt_sfincs; print(hydromt.__version__, hydromt_sfincs.__version__)"
conda activate floodtwin
```

The stable HydroMT-SFINCS 1.2.2 release declares HydroMT `>=0.10.1,<1.0`. Its [source requirements](https://github.com/Deltares/hydromt_sfincs/blob/v1.2.2/pyproject.toml) and [installation guide](https://deltares.github.io/hydromt_sfincs/latest/getting_started/installation.html) support a separate conda-forge environment. It does not install the SFINCS solver.

The tested import command is:

```powershell
& "$env:USERPROFILE\Miniforge3\Scripts\conda.exe" run -n hydromt-sfincs python -c "import hydromt, hydromt_sfincs; print(hydromt.__version__, hydromt_sfincs.__version__)"
```

It printed `0.10.1 1.2.2`.

## SFINCS solver

The [Deltares download portal](https://download.deltares.nl/en/sfincs/) supplied the official `SFINCS_2026_01_release.zip` inside a user-provided outer `SFINCS.zip`. Its extracted executable is `docker/solver/SFINCS_2026_01_release/SFINCS_v2.4.0_Galibier_release_exe/sfincs.exe`. The startup banner reports **v2.4.0 Galibier Release**, build date **2026-06-11**. Solver binaries under `docker/` are ignored by Git.

The local `sfincs.exe` SHA-256 is `4EF0D62212FE3B23B0DD6BBBB06A0CE01961B38C7B1089CE6EA040145EE1E673` (recorded for local provenance; no published checksum comparison was available here).

From the repository root, this tested smoke command launches SFINCS in an empty working directory:

```powershell
$sfincsExe = (Get-ChildItem .\docker\solver -Recurse -Filter sfincs.exe -File | Select-Object -First 1).FullName
New-Item -ItemType Directory -Path .\docker\smoke -Force | Out-Null
Push-Location .\docker\smoke
try { & $sfincsExe; Write-Output "SFINCS exit code: $LASTEXITCODE" } finally { Pop-Location }
```

The executable printed its version and then exited with code **2** because `sfincs.inp` was absent. That verifies executable startup, **not** a completed flood simulation. When Module 3 creates a real model folder, enter that folder and run `& $sfincsExe`; SFINCS reads model input and writes outputs relative to the current working directory. Keep the DLL files beside `sfincs.exe`. The Windows route needs no Docker volume mount. Compatibility between HydroMT-generated model files and this newer SFINCS release must be checked with a real model in Module 3.

If Docker becomes available instead, the [SFINCS 2.2.0 release](https://github.com/Deltares/SFINCS/releases/tag/v2.2.0_col_dEze_release) publishes the following compatible pinned image tag; it has **not** been pulled or tested here:

```powershell
docker pull deltares/sfincs-cpu:sfincs-v2.2.0-col-dEze-Release
docker image inspect deltares/sfincs-cpu:sfincs-v2.2.0-col-dEze-Release
```

The planned container invocation (after Module 3 generates an actual model) is `docker run --rm -v "${PWD}:/data" deltares/sfincs-cpu:sfincs-v2.2.0-col-dEze-Release` from that model directory. A pulled image alone does not verify solver startup.

## Frontend

```powershell
cd frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. To verify the production build, run `npm run build`. Set `VITE_BACKEND_URL` in `frontend/.env.local` if the backend uses a different address. This is only future map integration configuration; no map library is installed yet.

The tested production build uses Vite 6.4.4 and React 18.3.1.

## Configuration and checks

Copy `.env.example` to `.env` and replace placeholders for later modules. The Module 0 health endpoint does not require credentials. `.env` is ignored by Git. The checker reads process environment variables; it does not load `.env` or print secrets. To set the solver path for a terminal session, use `$env:SFINCS_EXECUTABLE = 'C:\path\to\sfincs.exe'`. For Linux/WSL, use Miniforge and Docker Linux installation guides, activate the same Conda YAML files, and use the POSIX equivalent for environment variables and `curl`.

Run the automated checks from the repository root:

```powershell
& "$env:USERPROFILE\Miniforge3\Scripts\conda.exe" run -n floodtwin --no-capture-output python -m pytest backend/tests -v -p no:cacheprovider
& "$env:USERPROFILE\Miniforge3\Scripts\conda.exe" run -n floodtwin --no-capture-output python scripts/check_environment.py
```

The `-p no:cacheprovider` option avoids a local `.pytest_cache` permissions warning observed on this host. The checker currently exits with code 0 and reports 0 failed checks. It verifies SFINCS startup in a temporary empty directory and recognizes the expected missing-input exit. If geospatial imports warn that `GDAL_DATA` is unset, use `conda run` or an activated Miniforge Prompt instead of directly invoking `envs\floodtwin\python.exe`.
