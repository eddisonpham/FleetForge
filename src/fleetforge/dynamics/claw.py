"""Claw station phase machine with grasp and drop effects (docs/04 section 5).

Each claw station runs its own phase machine and unloads its own conveyor line. A raw box goes to
the assembler; a refined box (``processed`` 1) comes out of a refiner and goes straight to
staging, so a plant can carry both routes at once.
"""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    CLAW_ACQUIRING,
    CLAW_HOLDING,
    CLAW_IDLE,
    CLAW_PICK,
    CLAW_RELEASE,
    CLAW_RELEASING,
    CLAW_TRANSFERRING,
    STAGING_CAPACITY,
    STATUS_ASSEMBLING,
    STATUS_DROPPED,
    STATUS_HELD,
    STATUS_STAGING,
)
from fleetforge.catalogue.materials import ASSEMBLY_CAPACITY
from fleetforge.rng import STREAM_GRASP, draw_mod
from fleetforge.world.state import World


def update_claw(world: World, index: int, action: int, world_seed: int | None = None) -> None:
    """Evaluate one claw once, handling only its current phase.

    ``update_claw(world, action, seed)`` addresses the first claw, which keeps the single-claw
    contract tests direct.
    """
    if world_seed is None:
        world_seed = int(action)
        action = int(index)
        index = 0
    claw = world.claws[index]
    phase = claw.phase
    if phase == CLAW_IDLE:
        if action == CLAW_PICK and _end_slot_occupied(world, index):
            claw.phase = CLAW_ACQUIRING
            claw.timer = 2
    elif phase == CLAW_ACQUIRING:
        claw.timer -= 1
        if claw.timer <= 0:
            _resolve_grasp(world, index, world_seed)
    elif phase == CLAW_HOLDING:
        if action == CLAW_RELEASE:
            claw.phase = CLAW_TRANSFERRING
            claw.timer = 3
    elif phase == CLAW_TRANSFERRING:
        claw.timer -= 1
        if claw.timer <= 0:
            claw.phase = CLAW_RELEASING
            claw.timer = 0
    elif phase == CLAW_RELEASING:
        _resolve_release(world, index, world_seed)


def _end_slot_occupied(world: World, index: int) -> bool:
    output = world.output_belt(index)
    slot = world.layout.claw_pick_slot(index)
    return output.slots[slot] >= 0


def _resolve_grasp(world: World, index: int, world_seed: int) -> None:
    claw = world.claws[index]
    claw.timer = 0
    if world.overlays.grasp_fail > 0:
        roll = draw_mod(world_seed, STREAM_GRASP, 1000, world.tick, 0)
        if roll < world.overlays.grasp_fail:
            world.counters.bump("grasp_failures")
            claw.phase = CLAW_IDLE
            return
    slot = world.layout.claw_pick_slot(index)
    output = world.output_belt(index)
    box_id = output.slots[slot]
    output.slots[slot] = -1
    world.box(box_id).status = STATUS_HELD
    claw.held_box = box_id
    world.counters.bump("exit_transport")
    claw.phase = CLAW_HOLDING


def _resolve_release(world: World, index: int, world_seed: int) -> None:
    claw = world.claws[index]
    if world.overlays.payload_drop > 0:
        roll = draw_mod(world_seed, STREAM_GRASP, 1000, world.tick, 1)
        if roll < world.overlays.payload_drop:
            world.box(claw.held_box).status = STATUS_DROPPED
            world.counters.bump("dropped")
            claw.held_box = -1
            claw.phase = CLAW_IDLE
            claw.timer = 0
            return
    box_id = claw.held_box
    box = world.box(box_id)
    if box.processed == 1:
        if len(world.staging) >= STAGING_CAPACITY:
            return  # the packing bench is full: hold the box and try again next tick
        box.status = STATUS_STAGING
        world.staging.append(box_id)
        world.counters.bump("exit_transfer")
        claw.held_box = -1
        claw.phase = CLAW_IDLE
        claw.timer = 0
        return
    if len(world.assembler) < ASSEMBLY_CAPACITY:
        box.status = STATUS_ASSEMBLING
        world.assembler.append(box_id)
        world.counters.bump("exit_transfer")
        claw.held_box = -1
        claw.phase = CLAW_IDLE
        claw.timer = 0


__all__ = ["update_claw"]
