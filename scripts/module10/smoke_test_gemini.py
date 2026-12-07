"""Small optional live Gemini model and manual tool-call test; no key output."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from google import genai
from google.genai import types

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.commander.providers.gemini import GeminiProvider  # noqa: E402
from backend.commander.service import CommanderService, INSTRUCTIONS  # noqa: E402
from backend.commander.tools import dispatch, schemas  # noqa: E402
from backend.commander.verification import grounded_answer, verify_tool_result  # noqa: E402


def run() -> dict:
    config = CommanderService.configuration()
    if config["provider"] != "gemini" or not config["configured"]:
        return {"status": "BLOCKED", "reason": "Set GEMINI_API_KEY and GEMINI_MODEL in ignored .env"}
    key = os.environ["GEMINI_API_KEY"]
    model = config["model"]
    timeout = int(config["timeout_seconds"] * 1000)
    try:
        client = genai.Client(api_key=key, http_options=types.HttpOptions(
            timeout=timeout, retry_options=types.HttpRetryOptions(attempts=1)))
        minimal = client.models.generate_content(model=model, contents="Reply with OK.",
            config=types.GenerateContentConfig(max_output_tokens=64, temperature=0))
        if not minimal.candidates or not minimal.candidates[0].content:
            raise RuntimeError("Minimal model response had no content")
        provider = GeminiProvider(key, model, config["timeout_seconds"],
            "What length of roads intersects AI-detected floodwater? Call analyze_flood_impact.",
            INSTRUCTIONS, schemas())
        provider.config.tool_config = types.ToolConfig(function_calling_config=types.FunctionCallingConfig(
            mode="ANY", allowed_function_names=["analyze_flood_impact"]))
        first = provider.generate()
        if len(first.calls) != 1 or first.calls[0].name != "analyze_flood_impact":
            raise RuntimeError("Gemini did not make the requested allowlisted function call")
        result = dispatch(first.calls[0].name, first.calls[0].arguments)
        verify_tool_result(result)
        provider.submit_result(first.calls[0], result)
        provider.config.tool_config = types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="NONE"))
        final = provider.generate()
        if final.calls:
            raise RuntimeError("Gemini called another tool after the result was supplied")
        if not final.text.strip():
            raise RuntimeError("Gemini returned no final explanation")
        answer, accepted = grounded_answer(final.text, [result])
        return {"status": "PASS", "provider": "gemini", "model": model,
                "minimal_model_access": True, "actual_function_call": first.calls[0].name,
                "final_explanation_present": bool(final.text.strip()),
                "model_wording_accepted": accepted,
                "verified_road_intersection_km": result["data"]["road_km_by_class"]["intersecting_detected_water"],
                "answer": answer, "evidence": [{"source_id": result["source_id"],
                                                "classification": result["classification"]}],
                "warnings": result["warnings"]}
    except Exception as exc:
        # Exception text can contain request details; expose only the class.
        return {"status": "FAIL", "provider": "gemini", "model": model,
                "error_type": type(exc).__name__, "http_status": getattr(exc, "code", None),
                "stage": "minimal_or_function_call"}


if __name__ == "__main__":
    outcome = run()
    out = ROOT / "results/module10"
    out.mkdir(parents=True, exist_ok=True)
    (out / "live_gemini_smoke.json").write_text(json.dumps(outcome, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in outcome.items() if key != "answer"}, ensure_ascii=True))
    raise SystemExit(0 if outcome["status"] == "PASS" else 2 if outcome["status"] == "BLOCKED" else 1)
