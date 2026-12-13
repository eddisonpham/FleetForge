"""Belts: progress accumulation, merging hand-offs and refiner intake (docs/04 section 5).

Slots are path positions: slot 0 is the entry cell, the last slot is the exit cell. A line may
receive from several upstream lines. The receiving entry slot is the collision point: only one
box can enter it per tick, and every other upstream line waits with its box at the end. Because
the lines are advanced from the last line back to the first, a freed entry slot can be used in the
same tick.

A refiner sits on one belt cell. It takes a box out of that cell, holds it for its cycle, and puts
the refined box back into the same cell when the cell is free. A broken refiner stops taking and
releasing, so the lane backs up behind it: that is the machine shutdown the disruptions model.
"""

from __future__ import annotations

from fleetforge.catalogue.entities import BELT_PERIOD_PERMILLE, STATUS_ON_BELT, STATUS_REFINING
from fleetforge.catalogue.materials import refined_product
from fleetforge.world.state import Belt, Processor, World


def update_belt(belt: Belt, handoff: Belt | None = None) -> bool:
    """Accumulate speed, then perform at most one advance."""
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


def receivers(world: World) -> dict[str, list[int]]:
    """Line index to the line indices that feed it, from the layout's source list."""
    by_id = {spec.id: index for index, spec in enumerate(world.layout.belts)}
    result: dict[str, list[int]] = {spec.id: [] for spec in world.layout.belts}
    for index, spec in enumerate(world.layout.belts):
        for source in spec.sources():
            if source in by_id:
                result[source].append(index)
    del by_id
    return result


def advance_belts(world: World) -> None:
    """Advance the lines from the last line backwards, honouring merges.

    A receiving entry slot accepts one box per tick. The sources of a merge are offered in line
    order, so the collision outcome is a pure function of the state.
    """
    feeds = receivers(world)
    for index in range(len(world.belts) - 1, -1, -1):
        spec = world.layout.belt(index)
        for receiver in feeds.get(spec.id, []):
            last = len(world.belts[index].slots) - 1
            if last < 0:
                continue
            target = world.belts[receiver]
            if world.belts[index].slots[last] >= 0 and target.slots[0] == -1:
                target.slots[0] = world.belts[index].slots[last]
                world.belts[index].slots[last] = -1
        update_belt(world.belts[index], handoff=None)


def update_processors(world: World) -> None:
    """Run every refiner once, after the lines have advanced.

    Order per machine: finish a cycle and put the refined box back; otherwise take a box waiting on
    its cell. A broken machine does neither, so its cell stays occupied and the line stalls.
    """
    for processor in world.processors:
        if world.overlays.machine_mask & (1 << _processor_index(world, processor)):
            processor.broken = True
            continue
        processor.broken = False
        if processor.box >= 0:
            if processor.timer > 0:
                processor.timer -= 1
                continue
            if _release(world, processor):
                continue
            continue
        _take(world, processor)


def _processor_index(world: World, processor: Processor) -> int:
    for index, candidate in enumerate(world.processors):
        if candidate is processor:
            return index
    return -1


def _release(world: World, processor: Processor) -> bool:
    belt = world.belts[processor.belt]
    slot = _cell_slot(world, processor)
    if slot < 0 or belt.slots[slot] != -1:
        return False
    box = world.box(processor.box)
    product = refined_product(box.material)
    if product >= 0:
        box.processed = 1
        box.material = product
    box.status = STATUS_ON_BELT
    belt.slots[slot] = box.id
    processor.box = -1
    processor.timer = 0
    return True


def _take(world: World, processor: Processor) -> None:
    belt = world.belts[processor.belt]
    slot = _cell_slot(world, processor)
    if slot < 0 or belt.slots[slot] < 0:
        return
    box = world.box(belt.slots[slot])
    belt.slots[slot] = -1
    box.status = STATUS_REFINING
    processor.box = box.id
    processor.timer = processor.ticks


def _cell_slot(world: World, processor: Processor) -> int:
    path = world.layout.belts[processor.belt].path
    try:
        return path.index(processor.cell)
    except ValueError:
        return -1


__all__ = ["advance_belts", "receivers", "update_belt", "update_processors"]
