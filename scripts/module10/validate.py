"""Verify SDK, configuration hygiene, tool evidence and offline test artifacts."""
from __future__ import annotations

import importlib.metadata
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.commander.service import CommanderService  # noqa: E402
from backend.commander.tools import FUNCTIONS, schemas  # noqa: E402
from scripts.module9.validate import validate as validate_tools  # noqa: E402
from scripts.module10.run_adversarial_tests import CASES, run  # noqa: E402


def validate() -> dict:
    sdk = importlib.metadata.version("google-genai")
    config = CommanderService.configuration()
    tools = validate_tools()
    adversarial = run()
    env_file = ROOT / ".env"
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert env_file.is_file() and ".env\n" in ignore.replace("\r\n", "\n")
    assert len(FUNCTIONS) == len(schemas()) == 9
    assert len(CASES) >= 15 and adversarial["failed"] == 0
    assert tools["status"] == "PASS"
    live_path = ROOT / "results/module10/live_gemini_smoke.json"
    live_status = json.loads(live_path.read_text(encoding="utf-8")).get("status") if live_path.exists() else "PENDING"
    return {"status": "PASS", "sdk": sdk, "selected_provider": config["provider"],
            "selected_model": config["model"], "key_present": config["key_present"],
            "tool_schemas": 9, "cached_tools_verified": tools["real_cached_tools_checked"],
            "adversarial_cases": adversarial["total"], "adversarial_failed": adversarial["failed"],
            "live_gemini": live_status if config["key_present"] else "BLOCKED_MISSING_KEY"}


if __name__ == "__main__":
    result = validate()
    out = ROOT / "results/module10"
    out.mkdir(parents=True, exist_ok=True)
    (out / "verification_results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
