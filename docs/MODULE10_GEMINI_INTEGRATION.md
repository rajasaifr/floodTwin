# Module 10: Gemini integration

FloodTwin Commander uses the official `google-genai` Python SDK 2.32.0 and manual `generate_content` function calling. The selected model is `gemini-3.5-flash-lite`. The originally configured `gemini-2.5-flash` returned HTTP 404 for this key, while a minimal request to the selected model succeeded on 2026-10-22. See the [Gemini API](https://ai.google.dev/gemini-api/docs), [function-calling guide](https://ai.google.dev/gemini-api/docs/function-calling), and [SDK package](https://pypi.org/project/google-genai/).

Copy `.env.example` to ignored `.env`, set `LLM_PROVIDER=gemini`, `GEMINI_MODEL=gemini-3.5-flash-lite`, and place the key after `GEMINI_API_KEY=`. Never commit `.env`. The optional OpenAI adapter remains selectable with `LLM_PROVIDER=openai`. `CommanderService.configuration()` loads `.env` through python-dotenv. No API key is returned by status or written to results.

The provider exposes the existing nine allowlisted read-only tools. Gemini automatic function execution is disabled; the Commander validates each function name and arguments before dispatch. The loop is bounded by the existing tool-call limit and timeout. Model content is preserved for Gemini thought signatures, and validated tool results return as function-response parts. `/commander/chat`, `/commander/status`, and `/commander/tools` retain their API contracts. CP-SAT remains in the isolated worker.

From the repository root in the `floodtwin` environment:

```powershell
python scripts/module10/smoke_test_gemini.py
python scripts/module10/validate.py
python -m pytest backend/tests -q -p no:cacheprovider
```

The live smoke test makes a minimal request, forces one `analyze_flood_impact` call, dispatches it locally, and obtains a final explanation. Its saved JSON contains no credentials. Live usage may incur API charges or quota consumption.
