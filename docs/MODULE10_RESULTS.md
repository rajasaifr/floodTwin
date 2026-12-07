# Module 10: results (2026-10-22)

- `google-genai` 2.32.0 installed in `floodtwin`.
- `gemini-2.5-flash` returned HTTP 404 for the configured key; `gemini-3.5-flash-lite` passed a minimal live request.
- The selected model made a real `analyze_flood_impact` function call. FloodTwin dispatched it through the existing validated tool and returned the stored 0.475133 km exploratory road-intersection value with source and uncertainty warnings. The final model wording was replaced by deterministic grounding (`model_wording_accepted=false`).
- All 25 mocked adversarial cases passed. This does not establish general model safety.
- Historical Nowshera SFINCS reconstruction and local satellite IoU remain blocked by the previously documented hydraulic and reference-data gaps.

Detailed machine-readable outcomes are in `results/module10/`. The backend regression count and legacy validators are recorded below after the final run.

## Final verification

- Full backend suite: **66 passed**, 4 library warnings (`python -m pytest backend/tests -q -p no:cacheprovider`). The initial run had two SFINCS failures caused by a placeholder solver path in the newly created local `.env`; pointing it to the existing verified executable resolved both. No solver code or outputs were changed.
- Module 5, 6, 7, 8, 9 and 10 validators: **PASS**. Module 5 formal accuracy remains **BLOCKED** for scientific reasons.
- Environment checker: **0 failed checks**; Python 3.11.17, Conda 26.7.2, HydroMT-SFINCS 1.2.2, SFINCS v2.4.0 startup, backend health and frontend installation all passed. Its optional runtime-value check was SKIP because the checker reads process variables, while Module 10 loads the ignored `.env` itself.
- Live Gemini smoke: **PASS** for minimal access, one actual allowlisted function call, local tool dispatch, final explanation and deterministic source-grounded answer. It does not prove all nine tools are selected correctly in every natural-language interaction; their schemas and dispatch are covered by offline tests.
