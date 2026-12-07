# FloodTwin hackathon demo: approximately five minutes

Launch production mode with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start_floodtwin.ps1 -Mode Production`, open `http://127.0.0.1:8000/`, and click **Start Guided Demo**. The seven-scene guide provides Next/Back controls. Load the page once before presenting to warm the local map and raster cache. The online basemap may need internet; local overlays still work if tiles fail.

| Time | Scene | What to show and say |
| --- | --- | --- |
| 0:00–0:35 | Overview | Show the fixed Nowshera study boundary and dated Sentinel-1 scene. This is a research prototype; mapped detections and artificial solver tests have distinct labels. |
| 0:35–1:10 | Satellite Intelligence | Switch to Sentinel-1 VV, then model score or detected-water mask. Toggle UNOSAT positive polygons. The model found 2.0851 km² of water-like pixels; local accuracy metrics are unavailable. |
| 1:10–1:45 | Infrastructure Impact | Show the 0.475133 km of mapped road centerlines intersecting AI-detected water, one very small building intersection, and zero mapped facilities meeting the criterion. Intersection is not confirmed damage or closure. |
| 1:45–2:30 | Emergency Routing | Calculate Qazi Medical Complex to DHQ Hospital. Compare normal 3.710833 km with cautious 4.352594 km; the cautious candidate avoids modeled-water intersection on this pair. Neither is guaranteed passable. |
| 2:30–3:15 | Rescue Optimization | Select limited resources: hypothetical CP-SAT serves weighted abstract demand 8 and leaves 5 units unmet. Show team routes and compare against the greedy baseline. Teams and demand are assumed, not real incidents. |
| 3:15–4:00 | AI Commander | Ask “What length of roads intersects AI-detected floodwater?” Show the returned read-only tool, source and warnings. If Gemini is unavailable, explain that deterministic map, route and optimization tools continue to function. |
| 4:00–5:00 | Flood Simulation | Enter the **separate artificial grid**. Play actual SFINCS output frames, switch to the barrier comparison and difference map, show the local depth redistribution and 0 m² flooded-area change at the declared threshold. Explain that historical reconstruction needs river boundaries, stage datum and channel geometry. |

The live Gemini example is optional if quota/network access is uncertain. Do not present mocked browser tests as a live model response. If SFINCS startup fails during the presentation, use the saved, verified synthetic output frames and state the failure. Use [final integration](MODULE13_FINAL_INTEGRATION.md) and [known limitations](MODULE13_KNOWN_LIMITATIONS.md) for judge questions.
