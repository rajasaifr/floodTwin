"""Manual Gemini function calling through the official google-genai SDK."""
from __future__ import annotations

import httpx
from google import genai
from google.genai import errors, types

from backend.commander.providers import ProviderFailure, ToolCall, Turn


class GeminiProvider:
    def __init__(self, key: str, model: str, timeout_seconds: float, prompt: str,
                 instructions: str, schemas: list[dict], client_factory=None):
        self.model = model
        self.client = (client_factory(api_key=key, timeout=timeout_seconds) if client_factory else
                       genai.Client(api_key=key, http_options=types.HttpOptions(
                           timeout=int(timeout_seconds * 1000), retry_options=types.HttpRetryOptions(attempts=1))))
        declarations = [types.FunctionDeclaration(name=item["name"],
            description=item["description"], parameters_json_schema=item["parameters"])
            for item in schemas]
        self.config = types.GenerateContentConfig(
            tools=[types.Tool(function_declarations=declarations)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="AUTO")),
            system_instruction=instructions, max_output_tokens=700, temperature=0)
        self.contents = [types.Content(role="user", parts=[types.Part.from_text(text=prompt)])]

    def generate(self) -> Turn:
        try:
            response = self.client.models.generate_content(model=self.model, contents=self.contents,
                                                           config=self.config)
        except errors.APIError as exc:
            status = getattr(exc, "code", None)
            if status == 429:
                raise ProviderFailure("Gemini rate limit reached; retry later", 429) from exc
            if status in (408, 504):
                raise ProviderFailure("Gemini request timed out", 504) from exc
            raise ProviderFailure("Gemini API request failed", 503) from exc
        except httpx.TimeoutException as exc:
            raise ProviderFailure("Gemini request timed out", 504) from exc
        except httpx.HTTPError as exc:
            raise ProviderFailure("Gemini connection failed", 503) from exc
        if not getattr(response, "candidates", None) or not response.candidates[0].content:
            raise ProviderFailure("Gemini returned no usable content", 502)
        content = response.candidates[0].content
        calls = []
        for part in content.parts or []:
            function = getattr(part, "function_call", None)
            if function:
                args = function.args
                if not isinstance(args, dict):
                    raise ProviderFailure("Invalid Gemini tool arguments", 422)
                calls.append(ToolCall(function.name, args, getattr(function, "id", None)))
        # Reuse the exact model content, including any thought signatures.
        self.contents.append(content)
        return Turn(response.text or "" if not calls else "", calls)

    def submit_result(self, call: ToolCall, result: dict) -> None:
        self.contents.append(types.Content(role="user", parts=[
            types.Part.from_function_response(name=call.name, response={"result": result})]))
