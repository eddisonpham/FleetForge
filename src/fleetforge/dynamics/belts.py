"""Belts: progress accumulation and front-to-back advance along a path (docs/04 section 5).

Slots are path positions: slot 0 is the entry cell, the last slot is the exit cell, and the
hand-off follows the layout's ``receives_from`` chain. A linear path behaves exactly as the
original two-belt line; an L-shaped path carries boxes around the corner.
"""

from __future__ import annotations

from fleetforge.catalogue.entities import BELT_PERIOD_PERMILLE
from fleetforge.world.state import Belt, World


def _belt_objects(world: World) -> list[Belt]:
    """Belt state objects in layout order."""
    objects = [world.belt_a, world.belt_b]
    return objects[: len(world.layout.belts)]


def update_belt(belt: Belt, handoff: Belt | None = None) -> bool:
    """Accumulate speed, then perform at most one advance.

    ``handoff`` is the receiving belt for the last slot. A belt with no handoff keeps its last
    box in place. Returns True when an advance happened.
    """
    belt.progress += belt.speed
    advanced = False
    while belt.progress >= BELT_PERIOD_PERMILLE:
        belt.progress -= BELT_PERIOD_PERMILLE
        _advance_once(belt, handoff)
        advanced = True
    return advanced


def _advance_once(belt: Belt, handoff: Belt | None) -> None:
    last = len(belt.slots) - 1
    if last < 0:
        return
    if handoff is not None and belt.slots[last] >= 0 and handoff.slots[0] == -1:
        handoff.slots[0] = belt.slots[last]
        belt.slots[last] = -1
    for slot in range(last, 0, -1):
        if belt.slots[slot] == -1 and belt.slots[slot - 1] >= 0:
            belt.slots[slot] = belt.slots[slot - 1]
            belt.slots[slot - 1] = -1


def advance_belts(world: World) -> None:
    """Advance the belts from the last line backwards, so a hand-off can use a freed slot."""
    belts = _belt_objects(world)
    for index in range(len(belts) - 1, -1, -1):
        spec = world.layout.belt(index)
        handoff = None
        receiver = index + 1
        if receiver < len(belts) and world.layout.belt(receiver).receives_from == spec.id:
            handoff = belts[receiver]
        update_belt(belts[index], handoff)


__all__ = ["advance_belts", "update_belt"]
