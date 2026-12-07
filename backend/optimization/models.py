"""Validated hypothetical planning inputs; geographic IDs refer to mapped OSM places."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Location(BaseModel):
    model_config = ConfigDict(extra="forbid")
    osm_id: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=1, max_length=150)
    kind: str = Field(min_length=1, max_length=50)
    coordinate: tuple[float, float]

    @field_validator("coordinate")
    @classmethod
    def coordinate_in_nowshera_corridor(cls, value: tuple[float, float]):
        lon, lat = value
        if not (71.88 <= lon <= 72.04 and 33.98 <= lat <= 34.08):
            raise ValueError("Location must be within the cached Nowshera road corridor")
        return value


class Team(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9_]{1,30}$")
    start_location_id: str
    capacity_units: int = Field(ge=1, le=5)
    capabilities: list[Literal["medical", "general"]] = Field(min_length=1, max_length=2)
    available: bool = True


class Destination(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9_]{1,30}$")
    location_id: str
    demand_units: int = Field(ge=1, le=5)
    priority: int = Field(ge=1, le=5)
    required_capability: Literal["medical", "general"]
    max_response_minutes: int = Field(ge=1, le=120)


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    classification: Literal["hypothetical_operational_scenario"]
    description: str
    routing_policy: Literal["normal", "cautious", "conservative"]
    planning_window_minutes: int = Field(ge=1, le=180)
    locations: list[Location] = Field(min_length=2, max_length=30)
    teams: list[Team] = Field(min_length=1, max_length=12)
    destinations: list[Destination] = Field(min_length=1, max_length=20)
    require_all_demand: bool = False

    @model_validator(mode="after")
    def check_references(self):
        places = [location.osm_id for location in self.locations]
        if len(places) != len(set(places)):
            raise ValueError("Duplicate location OSM ID")
        if len({team.id for team in self.teams}) != len(self.teams):
            raise ValueError("Duplicate team ID")
        if len({item.id for item in self.destinations}) != len(self.destinations):
            raise ValueError("Duplicate destination ID")
        if any(team.start_location_id not in places for team in self.teams):
            raise ValueError("Team start location is not mapped")
        if any(item.location_id not in places for item in self.destinations):
            raise ValueError("Destination location is not mapped")
        return self
