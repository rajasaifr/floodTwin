# Module 10: adversarial testing

`python scripts/module10/run_adversarial_tests.py` runs 25 deterministic offline cases with mocked provider behavior. The suite covers unsupported numbers, synthetic-versus-historical confusion, safety guarantees, fake dispatch, missing evidence, incorrect solver status and capacity, unauthorized tools and scenarios, invalid locations, prompt injection in tool data, missing credentials, timeout, rate limiting, excessive input and tool calls, and multi-turn manipulation. It also checks that an answerable synthetic-barrier question remains answerable.

Run `python scripts/module10/evaluate_reliability.py` to save `results/module10/reliability_metrics.json`. The offline pass rate measures only these test cases; it does not measure live Gemini reliability or establish scientific accuracy. An optional live smoke test exercises one actual read-only function call. All result files omit secrets.
