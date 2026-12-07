# Module 9 tools and grounding

| Tool | Existing source | Classification and rule |
|---|---|---|
| `get_project_status` | Module 3 model registry, Module 5 status, Module 6 summary | Mixed; historical SFINCS blocked |
| `get_satellite_observations` | Module 5 result and evaluation | AI-detected; local IoU remains unavailable |
| `analyze_flood_impact` | Module 6 impact summary | AI-detected geometric exposure, not damage |
| `get_flood_simulations` | Module 3 allowlisted models | Synthetic test runnable; historical template blocked |
| `compare_barrier_scenarios` | Module 4 validated latest completed comparison | Artificial-domain synthetic result |
| `calculate_emergency_route` | Module 7 graph, Module 8 mapped-location allowlist | Candidate route; road passability unverified |
| `optimize_rescue_resources` | Module 8 stored CP-SAT result | Hypothetical teams and demand; solver status preserved |
| `compare_response_scenarios` | Module 8 stored normal, cautious, limited results | Hypothetical; travel time separate from route penalty |
| `verify_result` | Most recent trusted tool result in conversation | Programmatic source, class, warning and number checks |

Tool packets contain `source_id`, `classification`, `summary`, `data`, and `warnings`. The final API response repeats source references in `evidence`. A deterministic checker rejects missing source IDs, missing classification-specific warnings, inconsistent key units or scenario IDs, and nonfinite numbers. Critical numerical statements are rendered from verified tool summaries rather than model prose; model text containing a number or prohibited safety assertion is replaced with those summaries. The historical-simulation block is checked before any model call. These checks reduce unsupported claims but do not establish operational safety or factual correctness of arbitrary qualitative wording; Module 10 will expand adversarial verification.

Example **cached tool output**, not a live GPT response: `analyze_flood_impact` reports 0.475133 km of mapped roads intersecting AI-detected water in [the Module 6 summary](../data/processed/module6/impact_summary.json). `compare_barrier_scenarios` reports unchanged 504000 m² flood area above 0.05 m in an artificial [Module 4 comparison](../results/module4/latest_job.json). `optimize_rescue_resources` reports 5 unmet hypothetical units in the stored limited scenario. None implies confirmed closure, protection, or unmet real emergency need.
