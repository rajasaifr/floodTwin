"""Run cached, exploratory satellite-model infrastructure overlay."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.impact.service import analyze  # noqa: E402


if __name__ == "__main__":
    print(json.dumps(analyze(), indent=2))
