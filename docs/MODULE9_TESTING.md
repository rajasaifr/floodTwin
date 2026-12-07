# Module 9 testing and limits

Run from the repository root in the `floodtwin` environment:

```powershell
python scripts/module9/validate.py
python -m pytest backend/tests/test_commander.py -q -p no:cacheprovider
python -m pytest backend/tests -q -p no:cacheprovider
python scripts/module9/smoke_test.py
```

`smoke_test.py` without `--live` does not call OpenAI. After setting a real key and an account-accessible function-calling model, run `python scripts/module9/smoke_test.py --live` for one small request. An unset key means live GPT integration remains **BLOCKED**, regardless of mocked test success. Do not put the key in the repository or frontend.

The automated tests mock Responses API calls and exercise strict schemas, dispatch, cached source data, unsupported locations, absent credentials, invalid model configuration, blocked historical simulation, synthetic and satellite warnings, unsupported numeric fallback, conversation continuity, tool-call limit, and API responses. The validator checks all nine tool contracts against cached results. Future Module 10 work should challenge semantic hallucinations, prompt injection, conflicting source records, and stronger claim-level attribution.

Verification on 22 October 2026: **9 Module 9 tests passed; 38 backend tests passed** (three upstream Rasterio deprecation warnings); the Module 9 validator passed nine contracts against cached sources. Module 5–8 validators passed and the environment checker reported zero failed checks. `smoke_test.py --live` returned **BLOCKED** because neither `OPENAI_API_KEY` nor `OPENAI_MODEL` is configured. A real GPT response has therefore not been verified.
