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


def resolve_amrs(world: World, actions: list[int]) -> None:
    """Apply every AMR action for one tick, in the layout's resolution mode.

    ``sequential`` is the default contract: AMRs act in id order, each against the updated world.
    ``simultaneous`` is the MAPF-style mode: pick and drop still run in id order, then all moves
    are resolved as one joint step. A robot may enter a cell another robot leaves this tick, so
    swaps and following become legal. Contested targets go to the carrier first, then to the
    robot whose turn it is (a rotation by tick, so no index always wins), and a move whose target
    is held by a robot that stays is refused. Every refused move counts as a blocked move.
    """
    if world.layout.amr_resolution != "simultaneous":
        for index, action in enumerate(actions):
            resolve_amr(world, index, action)
        return
    movers: dict[int, tuple[int, int]] = {}
    for index, action in enumerate(actions):
        if action in MOVE_DELTAS:
            amr = world.amrs[index]
            dx, dy = MOVE_DELTAS[action]
            target = (amr.x + dx, amr.y + dy)
            if not world.layout.standable(*target):
                world.counters.bump("blocked_moves")
                continue
            movers[index] = target
        elif action != 0:
            resolve_amr(world, index, action)
    count = len(world.amrs)
    claims: dict[tuple[int, int], list[int]] = {}
    for index, target in movers.items():
        claims.setdefault(target, []).append(index)
    for ids in claims.values():
        if len(ids) > 1:
            winner = min(ids, key=lambda index: _priority(world, index, count))
            for index in ids:
                if index != winner:
                    del movers[index]
                    world.counters.bump("blocked_moves")
    stayers = {index for index in range(count) if index not in movers}
    changed = True
    while changed:
        changed = False
        held = {(world.amrs[index].x, world.amrs[index].y) for index in stayers}
        for index in list(movers):
            if movers[index] in held:
                del movers[index]
                stayers.add(index)
                world.counters.bump("blocked_moves")
                changed = True
    for index, target in movers.items():
        world.amrs[index].x, world.amrs[index].y = target


def _priority(world: World, index: int, count: int) -> tuple[int, int]:
    """Lower wins a contested cell: carriers first, then a rotation that moves every tick."""
    carrying = 0 if world.amrs[index].carrying >= 0 else 1
    return (carrying, (index - world.tick) % count)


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


__all__ = ["occupied_cells", "resolve_amr", "resolve_amrs"]
