# Module 9 Commander architecture

One backend Commander uses the [OpenAI Responses API function-calling protocol](https://developers.openai.com/api/docs/guides/function-calling). The model selects one of nine strict-schema functions; Python validates arguments with Pydantic, calls an allowlisted FloodTwin service, checks provenance and scientific classification, and returns the result as a `function_call_output`. At most four tool calls are allowed per chat request. The service uses `store=False`, a 700-token output cap per API response, configurable 1–120 second timeout, and no automatic OpenAI retries.

The Commander defaults to **read-only cached results**. It never starts a SFINCS run or a new OR-Tools solve, and never accepts arbitrary paths or shell commands. Module 7 routing is calculated only between eight mapped, allowlisted OSM locations. Modules 3–4 remain synthetic; historical Nowshera SFINCS reconstruction is explicitly blocked. API routes are `GET /commander/status`, `GET /commander/tools`, and `POST /commander/chat`.

Configure the backend process with `OPENAI_API_KEY`, a verified function-calling `OPENAI_MODEL`, and `OPENAI_TIMEOUT_SECONDS` (default 30). No model ID or credential is hardcoded. The key is not returned by the API. If the key or model is absent, status is `not_configured` and chat returns HTTP 503; deterministic Module 3–8 endpoints continue to work.

Conversation IDs are random 32-character hex values. Only the last four user questions and trusted result summaries are retained for up to 30 minutes in memory, with a 50-conversation limit. No model-generated statement becomes trusted evidence. Restarting the backend clears conversations. Tool logs contain the tool name, success or failure, and duration, without question text or credentials.

Example request:

```powershell
$body = @{ message = "Compare the normal and cautious rescue scenarios" } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/commander/chat -Method Post -ContentType application/json -Body $body
```

The response includes `answer`, `conversation_id`, `tool_calls`, `evidence`, `warnings`, and `status`. A follow-up sends the returned `conversation_id`. If no trusted tool result is produced, chat fails rather than returning an unsupported answer.
