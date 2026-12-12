"""The delivery van: it loads finished products from the shelf and takes them away.

Products on the shelf are the storage stock. A visit removes them for good, which is the only
way a box leaves the building with a sale (docs/04 section 9.4).
"""

from __future__ import annotations

from fleetforge.catalogue.entities import STATUS_SHIPPED
from fleetforge.catalogue.materials import (
    VAN_AWAY,
    VAN_CAPACITY,
    VAN_CYCLE_TICKS,
    VAN_DOCKED,
    VAN_FIRST_DOCK,
    VAN_LOAD_TICKS,
)
from fleetforge.world.state import World


def shelf_queue(world: World) -> list[int]:
    """Delivered box ids in delivery order (lowest id first)."""
    return [box.id for box in world.boxes if box.status == 5]


def update_van(world: World) -> int:
    """Run one van tick; returns how many boxes left the building this tick (0 or 1)."""
    van = world.van
    if van.phase == VAN_AWAY:
        van.timer -= 1
        if van.timer <= 0:
            van.phase = VAN_DOCKED
            van.timer = VAN_LOAD_TICKS
            van.load = 0
        return 0
    shipped = 0
    if van.load < VAN_CAPACITY:
        queue = shelf_queue(world)
        if queue:
            box = world.box(queue[0])
            box.status = STATUS_SHIPPED
            box.shipped_tick = world.tick
            van.load += 1
            world.counters.bump("shipped")
            shipped = 1
    van.timer -= 1
    if van.timer <= 0:
        van.phase = VAN_AWAY
        van.timer = VAN_CYCLE_TICKS
    return shipped


__all__ = ["shelf_queue", "update_van", "VAN_FIRST_DOCK"]
