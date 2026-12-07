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
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, LayoutSpec


class SessionRequest(BaseModel):
    """Body for ``POST /api/sessions``."""

    scenario: str = "nominal"
    overrides: dict[str, Any] = Field(default_factory=dict)
    controllers: dict[str, str] | None = None
    observation_level: int | None = None
    seeds: dict[str, int] | None = None
    backend: str = "auto"
    human_wait: bool = True


class ValidateRequest(BaseModel):
    deep: bool = False


class CounterfactualRequest(BaseModel):
    remove: int
    mode: str = "recorded"


def layout_payload(layout: LayoutSpec = DEFAULT_LAYOUT) -> dict[str, Any]:
    """The map the viewer draws, built from a layout spec."""
    first = layout.belts[0]
    second = layout.belts[1] if len(layout.belts) > 1 else None
    return {
        "id": layout.id,
        "grid": {"width": layout.width, "height": layout.height},
        "cells": {
            "infeed_buffer": list(layout.infeed_buffer),
            "infeed_pick": list(layout.infeed_pick),
            "belt_load": list(layout.belt_load),
            "belt_a": [list(cell) for cell in first.path],
            "belt_b": [list(cell) for cell in second.path] if second else [],
            "claw_base": list(layout.claw_base),
            "staging": list(layout.staging),
            "staging_pick": list(layout.staging_pick),
            "shelf_drop": list(layout.shelf_drop),
            "shelf": [list(cell) for cell in layout.shelf],
            "obstacles": [list(cell) for cell in layout.obstacles],
        },
        "belts": [
            {
                "id": belt.id,
                "path": [list(cell) for cell in belt.path],
                "receives_from": belt.receives_from,
            }
            for belt in layout.belts
        ],
        "amr_starts": [list(cell) for cell in layout.amr_starts],
        "constants": {
            "belt_slots": BELT_SLOTS,
            "belt_period_permille": BELT_PERIOD_PERMILLE,
            "infeed_capacity": INFEED_CAPACITY,
            "staging_capacity": STAGING_CAPACITY,
            "claw_acquire_ticks": CLAW_ACQUIRE_TICKS,
            "claw_transfer_ticks": CLAW_TRANSFER_TICKS,
        },
    }


__all__ = [
    "CounterfactualRequest",
    "SessionRequest",
    "ValidateRequest",
    "layout_payload",
]
