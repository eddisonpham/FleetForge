"""Request bodies and static payloads for the server (docs/09 section 7)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from fleetforge.catalogue.entities import (
    BELT_A_CELLS,
    BELT_B_CELLS,
    BELT_LOAD,
    BELT_PERIOD_PERMILLE,
    BELT_SLOTS,
    CLAW_ACQUIRE_TICKS,
    CLAW_BASE,
    CLAW_TRANSFER_TICKS,
    GRID_HEIGHT,
    GRID_WIDTH,
    INFEED_BUFFER,
    INFEED_CAPACITY,
    INFEED_PICK,
    OBSTACLES,
    SHELF_CELLS,
    SHELF_DROP,
    STAGING_CAPACITY,
    STAGING_CELL,
    STAGING_PICK,
)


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


def layout_payload() -> dict[str, Any]:
    """The static map the viewer draws, plus the constants it needs."""
    return {
        "grid": {"width": GRID_WIDTH, "height": GRID_HEIGHT},
        "cells": {
            "infeed_buffer": list(INFEED_BUFFER),
            "infeed_pick": list(INFEED_PICK),
            "belt_load": list(BELT_LOAD),
            "belt_a": [list(cell) for cell in BELT_A_CELLS],
            "belt_b": [list(cell) for cell in BELT_B_CELLS],
            "claw_base": list(CLAW_BASE),
            "staging": list(STAGING_CELL),
            "staging_pick": list(STAGING_PICK),
            "shelf_drop": list(SHELF_DROP),
            "shelf": [list(cell) for cell in SHELF_CELLS],
            "obstacles": [list(cell) for cell in OBSTACLES],
        },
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
