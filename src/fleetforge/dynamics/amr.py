"""AMR rules: moves, pick and drop (docs/04 section 5)."""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    AMR_DROP,
    AMR_PICK,
    MOVE_DELTAS,
    STATUS_CARRIED,
    STATUS_DELIVERED,
    STATUS_ON_BELT,
)
from fleetforge.errors import SimulationError
from fleetforge.world.state import World


def occupied_cells(world: World) -> set[tuple[int, int]]:
    """Cells currently occupied by an AMR."""
    return {(amr.x, amr.y) for amr in world.amrs}


def resolve_amr(world: World, index: int, action: int) -> None:
    """Apply one AMR action against the current world (AMRs resolve in id order)."""
    amr = world.amrs[index]
    if action in MOVE_DELTAS:
        dx, dy = MOVE_DELTAS[action]
        nx, ny = amr.x + dx, amr.y + dy
        blocked = not world.layout.standable(nx, ny) or any(
            other.x == nx and other.y == ny for other in world.amrs
        )
        if blocked:
            world.counters.bump("blocked_moves")
            return
        amr.x, amr.y = nx, ny
        return
    if action == AMR_PICK:
        _pick(world, index)
        return
    if action == AMR_DROP:
        _drop(world, index)
        return
    if action == 0:
        return
    raise SimulationError(f"amr_{index}: unknown action {action}")


def _pick(world: World, index: int) -> None:
    amr = world.amrs[index]
    if amr.carrying >= 0:
        raise SimulationError(f"amr_{index} picked while already carrying")
    cell = (amr.x, amr.y)
    spawn = world.spawn_index(cell)
    if spawn >= 0:
        queue = world.infeed_buffers[spawn]
        if not queue:
            # Another AMR emptied this spawn point earlier this tick; the mask was true at the
            # start of the tick, so the action is lost rather than invalid.
            world.counters.bump("blocked_moves")
            return
        box_id = queue.pop(0)
    elif cell in world.layout.staging_pick_cells():
        if not world.staging:
            world.counters.bump("blocked_moves")
            return
        box_id = world.staging.pop(0)
    else:
        raise SimulationError(f"amr_{index} picked at {cell} with nothing to pick")
    world.box(box_id).status = STATUS_CARRIED
    amr.carrying = box_id


def _drop(world: World, index: int) -> None:
    amr = world.amrs[index]
    if amr.carrying < 0:
        raise SimulationError(f"amr_{index} dropped while carrying nothing")
    box = world.box(amr.carrying)
    cell = (amr.x, amr.y)
    loads = world.layout.belt_loads
    if cell in loads and box.processed == 0:
        line = world.belts[loads.index(cell)]
        if line.slots[0] == -1:
            line.slots[0] = box.id
            box.status = STATUS_ON_BELT
            world.counters.bump("exit_supply")
            amr.carrying = -1
            return
    if cell in world.layout.shelf_drops() and box.processed == 1:
        box.status = STATUS_DELIVERED
        box.delivered_tick = world.tick
        world.counters.bump("delivered")
        amr.carrying = -1
        return
    raise SimulationError(f"amr_{index} cannot drop box {box.id} at {cell}")


__all__ = ["occupied_cells", "resolve_amr"]
