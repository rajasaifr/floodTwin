"""Optional single live Responses API call; never runs without --live."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.commander.models import ChatRequest  # noqa: E402
from backend.commander.service import CommanderError, service  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Spend credits on one small real API request")
    args = parser.parse_args()
    status = service.status()
    if not args.live:
        print(json.dumps({"status": "SKIP", "reason": "Use --live for one real API call", "configuration": status}))
        return 0
    if status["status"] != "ready":
        print(json.dumps({"status": "BLOCKED", "reason": "OPENAI_API_KEY and OPENAI_MODEL are required"}))
        return 2
    try:
        result = service.chat(ChatRequest(message="What is the project status? Use one tool."))
    except CommanderError as exc:
        print(json.dumps({"status": "FAIL", "reason": str(exc)}))
        return 1
    print(json.dumps({"status": "PASS", "answer": result["answer"],
                      "evidence": result["evidence"], "warnings": result["warnings"]}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
