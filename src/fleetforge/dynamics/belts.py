"""Belts: progress accumulation and front-to-back advance (docs/04 section 5)."""

from __future__ import annotations

from fleetforge.catalogue.entities import BELT_PERIOD_PERMILLE, BELT_SLOTS
from fleetforge.world.state import Belt, World


def update_belt(belt: Belt, handoff: Belt | None = None) -> bool:
    """Accumulate speed, then perform at most one advance.

    ``handoff`` is the receiving belt for a slot-4 box (belt A hands to belt B). A belt with no
    handoff keeps its slot-4 box in place. Returns True when an advance happened.
    """
    belt.progress += belt.speed
    advanced = False
    while belt.progress >= BELT_PERIOD_PERMILLE:
        belt.progress -= BELT_PERIOD_PERMILLE
        _advance_once(belt, handoff)
        advanced = True
    return advanced


def _advance_once(belt: Belt, handoff: Belt | None) -> None:
    if handoff is not None and belt.slots[BELT_SLOTS - 1] >= 0 and handoff.slots[0] == -1:
        handoff.slots[0] = belt.slots[BELT_SLOTS - 1]
        belt.slots[BELT_SLOTS - 1] = -1
    for slot in range(BELT_SLOTS - 1, 0, -1):
        if belt.slots[slot] == -1 and belt.slots[slot - 1] >= 0:
            belt.slots[slot] = belt.slots[slot - 1]
            belt.slots[slot - 1] = -1


def advance_belts(world: World) -> None:
    """Advance belt B first, then belt A, so a hand-off can use a slot just freed."""
    update_belt(world.belt_b)
    update_belt(world.belt_a, world.belt_b)


__all__ = ["advance_belts", "update_belt"]
