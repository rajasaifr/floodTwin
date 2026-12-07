# Module 13 local deployment

## Windows local production mode

Prerequisites: Miniforge/Conda with the `floodtwin` environment, Node.js/npm, installed frontend packages (`cd frontend; npm.cmd ci` if missing), and local data/model artifacts prepared by Modules 0–12. A configured `.env` is needed only for live Gemini chat. Keep `.env` outside shared screenshots and source control.

From `E:\ALI\floodTwin`:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start_floodtwin.ps1 -Mode Production
```

The script verifies Conda imports and npm, refuses occupied ports, builds the frontend, starts Uvicorn on `127.0.0.1:8000`, checks `/health` and `/`, and prints the URL. Press Enter to stop. It records the listener PIDs it started and stops only those processes. The built frontend uses same-origin API requests; `.env` and the Gemini key are never bundled into the browser. Validate startup/shutdown automatically with `-SmokeTest`.

For development, use `-Mode Development`, then open `http://127.0.0.1:5173/`. It starts FastAPI on 8000 and Vite on 5173. For a direct manual start, run `conda run --no-capture-output -n floodtwin python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000` from the root after `cd frontend; npm.cmd run build`. For a hot-reload frontend, run `npm.cmd run dev` in `frontend` in a second terminal.

The SFINCS Windows executable remains in `docker/solver/`; the allowlisted synthetic simulation API uses the existing controlled service. Running a historical Nowshera simulation is blocked by data gaps. The browser may need internet for OpenStreetMap tiles and Gemini. Local overlays remain available when tiles fail, and deterministic map/routing/optimization views remain available when Gemini fails.

## Public hosting assessment

No public deployment was performed. The current application binds to loopback, has no user authentication, includes multi-gigabyte potential geospatial assets, runs local SFINCS executables, and would require controlled persistent storage, rate limits, API-key quota protection, request authentication, HTTPS, logs, and a deployment-specific data license review. A public preview should use a separate deployment design, bounded read-only artifact delivery, and explicit owner approval. Never expose `.env` or unrestricted solver execution.

## Verification

Run `conda run --no-capture-output -n floodtwin python scripts/module13/validate.py` after building the frontend and running `node tests/final_demo.mjs` from `frontend` against the local production site. Run `python -m pytest backend/tests -q -p no:cacheprovider`, Modules 5–12 validators, `scripts/check_environment.py`, `npm.cmd run build`, and `npm.cmd run test:browser` for full regression.
