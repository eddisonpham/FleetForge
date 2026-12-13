"""Pydantic models for the scenario file (docs/09 section 6). Strict, frozen, no extras."""

from __future__ import annotations

import hashlib
import json
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from fleetforge.catalogue.entities import (
    ARRIVAL_PERMILLE,
    DEFAULT_DURATION_BANDS,
    DEFAULT_SEVERITY_BANDS,
    EVENT_TYPE_NAMES,
    HORIZON,
    LAYOUT_ID,
    WARMUP_TICKS,
)

MAX_SEED = 2**63 - 1
MAX_RATE_PPM = 1_000_000
Tier = Literal["nominal", "single", "compound", "shifted", "recovery"]


class StrictModel(BaseModel):
    """Strict, frozen model with unknown fields rejected."""

    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")


SeedValue = Annotated[int, Field(ge=0, le=MAX_SEED)]


class Seeds(StrictModel):
    """The four master seeds (docs/07 section 2)."""

    world: SeedValue = 0
    events: SeedValue = 1
    sensor: SeedValue = 2
    controller: SeedValue = 3


class Band(StrictModel):
    """Severity and duration band for one disruption type (docs/09 section 6)."""

    severity_low: Annotated[int, Field(ge=0, le=5000)]
    severity_high: Annotated[int, Field(ge=0, le=5000)]
    duration_low: Annotated[int, Field(ge=1, le=10_000)]
    duration_high: Annotated[int, Field(ge=1, le=10_000)]


class ScriptedEvent(StrictModel):
    """A scripted event listed in the scenario (docs/06 section 5)."""

    type: str
    target: str
    onset: Annotated[int, Field(ge=0)]
    duration: Annotated[int, Field(ge=1)]
    severity: Annotated[int, Field(ge=0, le=5000)] | None = None
    agents: Annotated[int, Field(ge=1, le=7)] | None = None

    @field_validator("type")
    @classmethod
    def _known_type(cls, value: str) -> str:
        if value not in EVENT_TYPE_NAMES:
            raise ValueError(f"unknown event type {value!r}")
        return value


class Disruptions(StrictModel):
    """Disruption generator settings (docs/06 sections 4 and 6)."""

    warmup: Annotated[int, Field(ge=0)] = WARMUP_TICKS
    cooldown: Annotated[int, Field(ge=0)] = 15
    max_concurrent: Annotated[int, Field(ge=1, le=3)] = 2
    rates_ppm: dict[str, Annotated[int, Field(ge=0, le=MAX_RATE_PPM)]] = Field(default_factory=dict)
    bands: dict[str, Band] = Field(default_factory=dict)
    scripted: list[ScriptedEvent] = Field(default_factory=list)

    @field_validator("rates_ppm")
    @classmethod
    def _known_rates(cls, value: dict[str, int]) -> dict[str, int]:
        for name in value:
            if name not in EVENT_TYPE_NAMES:
                raise ValueError(f"unknown event type {name!r} in rates_ppm")
        return value

    @field_validator("bands")
    @classmethod
    def _known_bands(cls, value: dict[str, Band]) -> dict[str, Band]:
        for name in value:
            if name not in EVENT_TYPE_NAMES:
                raise ValueError(f"unknown event type {name!r} in bands")
        return value


class Scenario(StrictModel):
    """A resolved, fully defaulted scenario. Immutable."""

    schema_version: Literal[1] = 1
    name: Annotated[str, Field(min_length=1, max_length=64)]
    description: str
    tier: Tier
    layout: Annotated[str, Field(min_length=1, max_length=64)] = LAYOUT_ID
    horizon: Annotated[int, Field(ge=100, le=2000)] = HORIZON
    arrival_permille: Annotated[int, Field(ge=0, le=1000)] = ARRIVAL_PERMILLE
    observation_level: Literal[0, 1, 2] = 1
    seeds: Seeds = Field(default_factory=Seeds)
    disruptions: Disruptions = Field(default_factory=Disruptions)
    controllers: dict[str, str] | None = None

    def canonical_payload(self) -> dict[str, Any]:
        """Resolved scenario as a canonical dictionary, excluding ``description``."""
        data: dict[str, Any] = self.model_dump(mode="json")
        data.pop("description", None)
        data["disruptions"]["rates_ppm"] = {
            name: int(self.disruptions.rates_ppm.get(name, 0)) for name in EVENT_TYPE_NAMES
        }
        return data

    def hash(self) -> str:
        """SHA-256 of the canonical scenario JSON (docs/07 section 3)."""
        payload = json.dumps(
            self.canonical_payload(), sort_keys=True, separators=(",", ":"), ensure_ascii=True
        )
        return hashlib.sha256(payload.encode("ascii")).hexdigest()

    def controllers_for_agents(self, amr_count: int = 2, claw_count: int = 1) -> dict[str, str]:
        """Controller id for every agent of a fleet, defaulting to ``fixed_roles``."""
        names = tuple(f"amr_{index}" for index in range(amr_count)) + tuple(
            f"claw_{index}" for index in range(claw_count)
        )
        base = dict.fromkeys(names, "fixed_roles")
        for name, value in (self.controllers or {}).items():
            if name in base:
                base[name] = value
        return base


def severity_range(type_index: int) -> tuple[int, int]:
    """Allowed severity range for one type (docs/09 section 6).

    Probabilities and speeds are 0..1000, the demand multiplier 1000..5000, and the
    fixed-severity types (belt_jam 0, amr_unavailable 1000, sensor_dropout 1000) are single-valued.
    """
    if type_index == 5:
        return 1000, 5000
    if type_index in (1, 4, 6, 7):
        fixed = DEFAULT_SEVERITY_BANDS[type_index][0]
        return fixed, fixed
    return 0, 1000


def default_band(type_index: int) -> tuple[int, int, int, int]:
    """Resolved band for one type: severity low/high then duration low/high."""
    return (
        DEFAULT_SEVERITY_BANDS[type_index][0],
        DEFAULT_SEVERITY_BANDS[type_index][1],
        DEFAULT_DURATION_BANDS[type_index][0],
        DEFAULT_DURATION_BANDS[type_index][1],
    )


__all__ = [
    "Band",
    "Disruptions",
    "MAX_SEED",
    "Scenario",
    "ScriptedEvent",
    "Seeds",
    "default_band",
    "severity_range",
]
