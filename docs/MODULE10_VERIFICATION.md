# Module 10: evidence verification

FloodTwin treats tool packets as the source of critical figures. The verification layer checks source IDs, classifications, warnings, finite numerical values, scenario IDs, solver statuses, assignment uniqueness and capacity, unmet-demand arithmetic, and selected intervention arithmetic. It rejects unsupported local accuracy claims and historical claims based on synthetic simulations. For model prose containing numbers or unsafe claims, the API returns deterministic summaries derived from verified tool packets. Other accepted prose is accompanied by those summaries and warnings.

This is bounded claim checking, not a proof that arbitrary natural language is factually correct. The 0.475133 km road intersection comes from `data/processed/module6/impact_summary.json` and is exploratory AI-detected exposure. It does not establish closure or safety. Synthetic SFINCS results and hypothetical rescue assignments remain labeled as such. Missing evidence is an error rather than an invitation to estimate.

`results/module10/verification_results.json` records SDK, tool and adversarial checks. `results/module10/live_gemini_smoke.json` records the live tool call and evidence. Reproduce with `python scripts/module10/validate.py` and `python scripts/module10/smoke_test_gemini.py` in the `floodtwin` environment.
