# Module 12 measured results

The machine-readable results are in `results/module12/evaluation_summary.json`, `workflow_results.json`, `performance_metrics.csv`, component JSON files, and seven figures. Module 12 validator: **PASS**, seven component evaluations, four integration workflows, seven HTTP 200 endpoints, seven generated figures and 22 performance records. A workflow PASS means integration behaved as designed; it does not clear the scientific blockers below.

| Component | Measured result |
| --- | --- |
| Synthetic SFINCS | Baseline repeat max depth difference 0 m; seven time steps, 228 active cells; 0.05 m crest: max local decrease 0.016240 m and increase 0.010776 m. Crests 0.10–0.50 m: max decrease 0.032994 m, increase 0.023526 m. Flooded-area change 0 m² at 0.05 m threshold for all tested crests. |
| Sentinel-1/Radiance | 20 Aug 2025 RTC scene; 249,210 valid 10 m pixels, 20,851 detected pixels (2.0851 km²); 777,800 m² positive UNOSAT overlap. Recorded CUDA inference 1.365419 s. Formal IoU, precision, recall, F1 **BLOCKED**. |
| OSM exposure sensitivity | At score 0.15/0.25/0.35: direct road intersections 0.605199/0.475133/0.431239 km. Building counts 1/1/0; mapped facilities 0/0/0. At 0.25, 30 m near-water roads 0.626095 km. |
| Candidate routing | Qazi–DHQ normal 3.710833 km, cautious/conservative 4.352594 km; modeled-water intersection falls from 0.304440 to 0 km on this candidate. CMH–city marker has no conservative path. Graph 7,733 nodes and 15,882 directed edges. |
| Hypothetical rescue allocation | CP-SAT weighted demand 22/22/8 and unmet abstract units 2/2/5 for normal/cautious/limited-resource scenarios. Greedy weighted demand 18/18/8. CP-SAT saved statuses are OPTIMAL and assignments pass independent constraint checks. Recorded solver times 0.002814/0.001497/0.000720 s. |
| Gemini | Nine recorded read-only live tool round trips (eight forced), one recorded natural tool selection and a two-turn continuation; 25/25 offline adversarial cases passed. Module 12 made zero Gemini API calls. |
| Dashboard | One local headless Edge run: initial map/data load 7,991.692 ms, raster switch 123.962 ms, route interaction 217.477 ms, scenario switch 27.230 ms, playback advance 1,377.645 ms. No page errors or unexpected API errors; expected mocked chat 503 handled. |

The first solver-run durations and baseline hashes are preserved in `simulation_evaluation.json`. The frontend bundle built with a large-chunk warning; this is a performance follow-up, not a build failure. Browser measurements are one-machine, one-sample timings, not production latency guarantees.

Verification commands/results: `python -m pytest backend/tests -q -p no:cacheprovider` → **70 passed, 5 Rasterio deprecation warnings**; `npm.cmd run build` → **PASS** (TypeScript and Vite); `npm.cmd run test:browser` → **PASS** (map, layers, routing, optimization, synthetic controls, mocked chat, mobile); Module 5–11 validator results are recorded in separate `results/module12/module*_validator.log` files; `scripts/check_environment.py` output is in `environment_checker.log`.
