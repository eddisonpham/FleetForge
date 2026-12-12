"""Claw station phase machine with grasp and drop effects (docs/04 section 5)."""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    CLAW_ACQUIRING,
    CLAW_HOLDING,
    CLAW_IDLE,
    CLAW_PICK,
    CLAW_RELEASE,
    CLAW_RELEASING,
    CLAW_TRANSFERRING,
    STATUS_ASSEMBLING,
    STATUS_DROPPED,
    STATUS_HELD,
)
from fleetforge.catalogue.materials import ASSEMBLY_CAPACITY
from fleetforge.rng import STREAM_GRASP, draw_mod
from fleetforge.world.state import World


def update_claw(world: World, action: int, world_seed: int) -> None:
    """Evaluate the claw once, handling only its current phase."""
    phase = world.claw.phase
    if phase == CLAW_IDLE:
        if action == CLAW_PICK and world.output_belt().slots[world.layout.claw_pick_slot()] >= 0:
            world.claw.phase = CLAW_ACQUIRING
            world.claw.timer = 2
    elif phase == CLAW_ACQUIRING:
        world.claw.timer -= 1
        if world.claw.timer <= 0:
            _resolve_grasp(world, world_seed)
    elif phase == CLAW_HOLDING:
        if action == CLAW_RELEASE:
            world.claw.phase = CLAW_TRANSFERRING
            world.claw.timer = 3
    elif phase == CLAW_TRANSFERRING:
        world.claw.timer -= 1
        if world.claw.timer <= 0:
            world.claw.phase = CLAW_RELEASING
            world.claw.timer = 0
    elif phase == CLAW_RELEASING:
        _resolve_release(world, world_seed)


def _resolve_grasp(world: World, world_seed: int) -> None:
    world.claw.timer = 0
    if world.overlays.grasp_fail > 0:
        roll = draw_mod(world_seed, STREAM_GRASP, 1000, world.tick, 0)
        if roll < world.overlays.grasp_fail:
            world.counters.bump("grasp_failures")
            world.claw.phase = CLAW_IDLE
            return
    slot = world.layout.claw_pick_slot()
    output = world.output_belt()
    box_id = output.slots[slot]
    output.slots[slot] = -1
    world.box(box_id).status = STATUS_HELD
    world.claw.held_box = box_id
    world.counters.bump("exit_transport")
    world.claw.phase = CLAW_HOLDING


def _resolve_release(world: World, world_seed: int) -> None:
    if world.overlays.payload_drop > 0:
        roll = draw_mod(world_seed, STREAM_GRASP, 1000, world.tick, 1)
        if roll < world.overlays.payload_drop:
            world.box(world.claw.held_box).status = STATUS_DROPPED
            world.counters.bump("dropped")
            world.claw.held_box = -1
            world.claw.phase = CLAW_IDLE
            world.claw.timer = 0
            return
    if len(world.assembler) < ASSEMBLY_CAPACITY:
        box_id = world.claw.held_box
        box = world.box(box_id)
        box.status = STATUS_ASSEMBLING
        world.assembler.append(box_id)
        world.counters.bump("exit_transfer")
        world.claw.held_box = -1
        world.claw.phase = CLAW_IDLE
        world.claw.timer = 0


__all__ = ["update_claw"]
