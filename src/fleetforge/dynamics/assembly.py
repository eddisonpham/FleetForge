"""The assembler: two raw materials become one finished product (docs/04 section 9.2)."""

from __future__ import annotations

from fleetforge.catalogue.entities import STAGING_CAPACITY, STATUS_CONSUMED, STATUS_STAGING
from fleetforge.catalogue.materials import best_pair
from fleetforge.world.state import World


def update_assembly(world: World) -> int:
    """Combine the most valuable pair per tick while the buffer and staging allow it.

    Returns the new product's box id, or -1. The buffer is scanned for the pair that sells for
    most, so the assembler builds a mixed pair when it can and two of a kind only when the buffer
    holds nothing else. Ties keep the earliest pair, so the choice is deterministic.
    """
    if len(world.assembler) < 2 or len(world.staging) >= STAGING_CAPACITY:
        return -1
    first, second, product = best_pair([world.box(box_id).material for box_id in world.assembler])
    if product < 0:
        return -1
    used = sorted((world.assembler[first], world.assembler[second]))
    for box_id in reversed(used):
        world.box(box_id).status = STATUS_CONSUMED
        world.assembler.remove(box_id)
    made = world.add_box(STATUS_STAGING, world.tick, processed=1, material=product)
    world.staging.append(made.id)
    world.counters.bump("combined")
    return made.id


__all__ = ["update_assembly"]
