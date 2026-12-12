"""T-CLW-1..6: the claw phase machine."""

from __future__ import annotations

from tests.helpers import add_belt_box, base_world

from fleetforge.catalogue.entities import (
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
from fleetforge.dynamics.claw import update_claw
from fleetforge.dynamics.masks import claw_mask


def world_with_payload() -> tuple[object, int]:
    world = base_world()
    box = add_belt_box(world, "belt_b", 4)
    return world, box


def test_acquire_timeline() -> None:
    """T-CLW-1: PICK at t gives HOLDING at t+2 and clears the pick slot."""
    world, box = world_with_payload()
    world.tick = 100
    update_claw(world, CLAW_PICK, 0)
    assert world.claw.phase == 1 and world.claw.timer == 2
    update_claw(world, 0, 0)
    assert world.claw.timer == 1
    assert world.belts[1].slots[4] == box
    update_claw(world, 0, 0)
    assert world.claw.phase == CLAW_HOLDING
    assert world.belts[1].slots[4] == -1
    assert world.claw.held_box == box
    assert world.box(box).status == STATUS_HELD
    assert world.counters.exit_transport == 1


def test_release_timeline() -> None:
    """T-CLW-2: RELEASE at t+3 reaches RELEASING at t+6 and the assembler at t+7."""
    world, box = world_with_payload()
    ticks = []
    for tick in range(20):
        world.tick = tick
        action = 0
        if tick == 0:
            action = CLAW_PICK
        elif tick == 3:
            action = CLAW_RELEASE
        update_claw(world, action, 0)
        ticks.append((world.claw.phase, world.claw.timer))
    assert ticks[0] == (1, 2)
    assert ticks[2][0] == CLAW_HOLDING
    assert ticks[3] == (CLAW_TRANSFERRING, 3)
    assert ticks[6] == (CLAW_RELEASING, 0)
    assert ticks[7] == (CLAW_IDLE, 0)
    assert world.staging == []
    assert world.assembler == [box]
    assert world.box(box).status == STATUS_ASSEMBLING
    assert world.box(box).processed == 0
    assert world.counters.exit_transfer == 1


def test_grasp_failure_overlay() -> None:
    """T-CLW-3: probability 1000 always fails; 0 never fails; the box stays."""
    world, box = world_with_payload()
    world.overlays.grasp_fail = 1000
    world.tick = 5
    update_claw(world, CLAW_PICK, 0)
    update_claw(world, 0, 0)
    update_claw(world, 0, 0)
    assert world.claw.phase == CLAW_IDLE
    assert world.belts[1].slots[4] == box
    assert world.counters.grasp_failures == 1
    assert world.claw.held_box == -1

    world2, box2 = world_with_payload()
    world2.tick = 5
    update_claw(world2, CLAW_PICK, 0)
    update_claw(world2, 0, 0)
    update_claw(world2, 0, 0)
    assert world2.claw.phase == CLAW_HOLDING
    assert world2.counters.grasp_failures == 0


def test_payload_drop_overlay() -> None:
    """T-CLW-4: probability 1000 always drops at release; the assembler is unchanged."""
    world, box = world_with_payload()
    world.overlays.payload_drop = 1000
    for tick in range(10):
        world.tick = tick
        action = CLAW_PICK if tick == 0 else CLAW_RELEASE if tick == 3 else 0
        update_claw(world, action, 0)
    assert world.claw.phase == CLAW_IDLE
    assert world.claw.held_box == -1
    assert world.assembler == []
    assert world.box(box).status == STATUS_DROPPED
    assert world.counters.dropped == 1


def test_full_assembler_waits_then_completes() -> None:
    """T-CLW-5: a full assembler keeps the claw waiting in RELEASING with the payload."""
    world, box = world_with_payload()
    for index in range(ASSEMBLY_CAPACITY):
        filler = world.add_box(STATUS_ASSEMBLING, 0, material=index % 3)
        world.assembler.append(filler.id)
    for tick in range(10):
        world.tick = tick
        action = CLAW_PICK if tick == 0 else CLAW_RELEASE if tick == 3 else 0
        update_claw(world, action, 0)
    assert world.claw.phase == CLAW_RELEASING
    assert world.claw.held_box == box
    assert world.counters.dropped == 0
    transfers = world.counters.exit_transfer
    world.assembler.pop(0)
    update_claw(world, 0, 0)
    assert world.claw.phase == CLAW_IDLE
    assert world.claw.held_box == -1
    assert world.assembler[-1] == box
    assert world.counters.exit_transfer == transfers + 1


def test_claw_masks_every_phase() -> None:
    """T-CLW-6: PICK only when idle with a payload, RELEASE only when holding."""
    world, _box = world_with_payload()
    assert claw_mask(world) == [True, True, False]
    world.claw.phase = 1
    assert claw_mask(world) == [True, False, False]
    world.claw.phase = CLAW_HOLDING
    assert claw_mask(world) == [True, False, True]
    world.claw.phase = CLAW_TRANSFERRING
    assert claw_mask(world) == [True, False, False]
    world.claw.phase = CLAW_RELEASING
    assert claw_mask(world) == [True, False, False]
    world.claw.phase = CLAW_IDLE
    world.belts[1].slots[4] = -1
    assert claw_mask(world) == [True, False, False]
