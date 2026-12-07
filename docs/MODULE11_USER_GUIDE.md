# Module 11 user guide

On Windows PowerShell, from `E:\ALI\floodTwin`:

```powershell
& 'C:\Users\ALI\miniforge3\envs\floodtwin\python.exe' -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd E:\ALI\floodTwin\frontend
& 'C:\Program Files\nodejs\npm.cmd' install
& 'C:\Program Files\nodejs\npm.cmd' run dev
```

Open `http://127.0.0.1:5173/`. To use a different backend URL, put `VITE_BACKEND_URL=http://127.0.0.1:8000` in `frontend/.env.local` before starting Vite. The root `.env` holds the Gemini key for the backend only. Never put `GEMINI_API_KEY` in a `VITE_` variable.

- **Overview** shows real cached statistics and the interactive study map.
- **Flood Simulation** has a separate artificial SFINCS scene. Choose baseline, barrier or difference; play the seven saved timesteps or explicitly run the allowlisted smoke test and paired barrier experiment. The numbers do not locate flooding in Nowshera.
- **Satellite Intelligence** toggles AI-detected polygons, UNOSAT 20 August polygons, Sentinel-1 VV imagery, detected-water mask, model score and opacity. Local IoU/F1 are unavailable.
- **Infrastructure Impact** highlights mapped intersections and nearby roads. These are exploratory geometry results.
- **Emergency Routing** uses mapped locations and three policies. A candidate route is not a verified safe route.
- **Rescue Optimization** loads saved hypothetical assignments or runs the bounded solver.
- **AI Commander** sends questions to `/commander/chat`, keeps the conversation ID, and displays evidence and warnings. If Gemini is unavailable, other views still work.

The map uses OpenStreetMap public tiles. For an offline presentation, serve an authorized local basemap or ensure network access; the local data overlays remain accessible either way. No Cesium token is required.
