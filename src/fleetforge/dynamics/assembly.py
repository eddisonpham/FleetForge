"""The assembler: two raw materials become one finished product (docs/04 section 9.2)."""

from __future__ import annotations

from fleetforge.catalogue.entities import STAGING_CAPACITY, STATUS_CONSUMED, STATUS_STAGING
from fleetforge.catalogue.materials import recipe_product
from fleetforge.world.state import World


def update_assembly(world: World) -> int:
    """Combine one pair per tick while the buffer and staging allow it.

    Returns the new product's box id, or -1. Ids leave the buffer in order, so the box order in
    the buffer is the arrival order and the produced material is a pure function of the ids.
    """
    if len(world.assembler) < 2 or len(world.staging) >= STAGING_CAPACITY:
        return -1
    first, second = world.assembler[0], world.assembler[1]
    product = recipe_product(world.box(first).material, world.box(second).material)
    if product < 0:
        return -1
    del world.assembler[:2]
    world.box(first).status = STATUS_CONSUMED
    world.box(second).status = STATUS_CONSUMED
    made = world.add_box(STATUS_STAGING, world.tick, processed=1, material=product)
    world.staging.append(made.id)
    world.counters.bump("combined")
    return made.id


__all__ = ["update_assembly"]
