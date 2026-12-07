"""Isolated CP-SAT entry point for processes that already loaded PyTorch."""
from __future__ import annotations

import json
import sys

from backend.optimization.models import Scenario
from backend.optimization.solver import _solve_assignment_local


def main() -> None:
    request = json.load(sys.stdin)
    scenario = Scenario.model_validate(request["scenario"])
    result = _solve_assignment_local(scenario, request["matrix"], request["max_seconds"])
    json.dump(result, sys.stdout, allow_nan=False)


if __name__ == "__main__":
    main()
