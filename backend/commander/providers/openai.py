"""Optional existing Responses API adapter."""
from __future__ import annotations

import json

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError

from backend.commander.providers import ProviderFailure, ToolCall, Turn


class OpenAIProvider:
    def __init__(self, key: str, model: str, timeout_seconds: float, prompt: str,
                 instructions: str, schemas: list[dict], client_factory=None):
        self.model = model
        self.instructions = instructions
        self.schemas = schemas
        self.client = (client_factory(api_key=key, timeout=timeout_seconds) if client_factory else
                       OpenAI(api_key=key, timeout=timeout_seconds, max_retries=0))
        self.inputs: list[dict] = [{"role": "user", "content": prompt}]

    def generate(self) -> Turn:
        try:
            response = self.client.responses.create(model=self.model, instructions=self.instructions,
                input=self.inputs, tools=self.schemas, tool_choice="auto", parallel_tool_calls=False,
                max_output_tokens=700, store=False)
        except RateLimitError as exc:
            raise ProviderFailure("OpenAI rate limit reached; retry later", 429) from exc
        except APITimeoutError as exc:
            raise ProviderFailure("OpenAI request timed out", 504) from exc
        except (APIConnectionError, APIStatusError) as exc:
            raise ProviderFailure("OpenAI API request failed", 503) from exc
        if response.status != "completed":
            raise ProviderFailure("OpenAI response did not complete", 502)
        calls = []
        for item in response.output:
            if item.type == "function_call":
                try:
                    args = json.loads(item.arguments)
                except (ValueError, TypeError) as exc:
                    raise ProviderFailure("Invalid tool-call arguments", 422) from exc
                if not isinstance(args, dict):
                    raise ProviderFailure("Invalid tool-call arguments", 422)
                calls.append(ToolCall(item.name, args, item.call_id))
        if calls:
            self.inputs.extend(item.model_dump(exclude_none=True) for item in response.output)
        return Turn(response.output_text or "", calls)

    def submit_result(self, call: ToolCall, result: dict) -> None:
        self.inputs.append({"type": "function_call_output", "call_id": call.call_id,
                            "output": json.dumps(result, allow_nan=False)})
