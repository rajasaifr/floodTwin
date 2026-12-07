"""Strict request and tool argument models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChatRequest(StrictModel):
    message: str = Field(min_length=2, max_length=1500)
    conversation_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")


class ChatResponse(StrictModel):
    answer: str
    conversation_id: str
    tool_calls: list[dict]
    evidence: list[dict]
    warnings: list[str]
    status: Literal["completed", "blocked"]


class EmptyArgs(StrictModel):
    pass


class RouteArgs(StrictModel):
    origin_location_id: str
    destination_location_id: str
    policy: Literal["normal", "cautious", "conservative"]


class OptimizationArgs(StrictModel):
    scenario_id: Literal["normal_conditions", "flood_aware", "limited_resources"]


class VerifyArgs(StrictModel):
    tool_name: Literal["get_project_status", "get_satellite_observations", "analyze_flood_impact",
                       "get_flood_simulations", "compare_barrier_scenarios", "calculate_emergency_route",
                       "optimize_rescue_resources", "compare_response_scenarios"]
