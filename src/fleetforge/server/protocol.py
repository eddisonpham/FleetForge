"""Request bodies and static payloads for the server (docs/09 section 7)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from fleetforge.catalogue.entities import (
    BELT_PERIOD_PERMILLE,
    BELT_SLOTS,
    CLAW_ACQUIRE_TICKS,
    CLAW_TRANSFER_TICKS,
    INFEED_CAPACITY,
    STAGING_CAPACITY,
)
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, LayoutSpec, layout_to_dict


class SessionRequest(BaseModel):
    """Body for ``POST /api/sessions``."""

    scenario: str = "nominal"
    overrides: dict[str, Any] = Field(default_factory=dict)
    controllers: dict[str, str] | None = None
    observation_level: int | None = None
    seeds: dict[str, int] | None = None
    layout: dict[str, Any] | str | None = None
    backend: str = "auto"
    human_wait: bool = True


class ValidateRequest(BaseModel):
    deep: bool = False


class CounterfactualRequest(BaseModel):
    remove: int
    mode: str = "recorded"


def layout_payload(layout: LayoutSpec = DEFAULT_LAYOUT) -> dict[str, Any]:
    """The map the viewer draws, built from a layout spec."""
    payload = layout_to_dict(layout)
    payload["constants"] = {
        "belt_slots": BELT_SLOTS,
        "belt_period_permille": BELT_PERIOD_PERMILLE,
        "infeed_capacity": INFEED_CAPACITY,
        "staging_capacity": STAGING_CAPACITY,
        "claw_acquire_ticks": CLAW_ACQUIRE_TICKS,
        "claw_transfer_ticks": CLAW_TRANSFER_TICKS,
    }
    return payload


__all__ = [
    "CounterfactualRequest",
    "SessionRequest",
    "ValidateRequest",
    "layout_payload",
]
