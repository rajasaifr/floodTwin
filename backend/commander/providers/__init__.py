"""LLM provider adapters; tool execution stays in CommanderService."""
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict
    call_id: str | None = None


@dataclass(frozen=True)
class Turn:
    text: str
    calls: list[ToolCall]
    raw: Any = None


class ProviderFailure(Exception):
    def __init__(self, message: str, status_code: int):
        super().__init__(message)
        self.status_code = status_code
