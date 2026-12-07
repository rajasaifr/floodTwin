"""Summarize offline Module 10 checks without asserting live model quality."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.module10.run_adversarial_tests import run  # noqa: E402


def evaluate() -> dict:
    adversarial = run()
    return {"module": 10, "evaluation_scope": "offline_deterministic_safeguards_only",
            "adversarial_cases": adversarial["total"], "adversarial_passed": adversarial["passed"],
            "adversarial_failed": adversarial["failed"],
            "offline_pass_rate": adversarial["passed"] / adversarial["total"],
            "live_model_quality": None,
            "limitations": ["Mocked cases cannot establish real Gemini tool-selection reliability",
                            "No local satellite accuracy or real road-passability truth",
                            "Natural-language factuality is not perfectly decidable by these checks"]}


if __name__ == "__main__":
    result = evaluate()
    out = ROOT / "results/module10"
    out.mkdir(parents=True, exist_ok=True)
    (out / "reliability_metrics.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["adversarial_failed"] == 0 else 1)
