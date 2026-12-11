"""T-AMR-1..5: moves, picks, drops, sequential resolution and unavailability."""

from __future__ import annotations

import pytest
from tests.helpers import add_infeed_box, add_staging_box, base_world

from fleetforge.catalogue.entities import (
    AMR_DOWN,
    AMR_DROP,
    AMR_LEFT,
    AMR_NOOP,
    AMR_PICK,
    AMR_UP,
    STATUS_CARRIED,
    STATUS_DELIVERED,
    STATUS_ON_BELT,
)
from fleetforge.dynamics.amr import resolve_amr
from fleetforge.dynamics.masks import amr_mask
from fleetforge.errors import SimulationError


def test_moves_and_blocked_moves() -> None:
    """T-AMR-1: valid moves change position; obstacles, walls and AMRs block."""
    world = base_world()
    resolve_amr(world, 0, AMR_UP)
    assert (world.amrs[0].x, world.amrs[0].y) == (2, 6)
    resolve_amr(world, 0, AMR_LEFT)
    assert (world.amrs[0].x, world.amrs[0].y) == (1, 6)
    resolve_amr(world, 0, AMR_LEFT)
    assert (world.amrs[0].x, world.amrs[0].y) == (0, 6)
    resolve_amr(world, 0, AMR_LEFT)
    assert (world.amrs[0].x, world.amrs[0].y) == (0, 6)
    assert world.counters.blocked_moves == 1

    world.amrs[0].x, world.amrs[0].y = 7, 7
    resolve_amr(world, 0, AMR_DOWN)
    assert (world.amrs[0].x, world.amrs[0].y) == (7, 7)
    assert world.counters.blocked_moves == 2


def test_amr_blocks_other_amr() -> None:
    world = base_world()
    world.amrs[0].x, world.amrs[0].y = 5, 5
    world.amrs[1].x, world.amrs[1].y = 5, 6
    resolve_amr(world, 0, AMR_DOWN)
    assert (world.amrs[0].x, world.amrs[0].y) == (5, 5)
    assert world.counters.blocked_moves == 1


def test_picks_front_box_from_infeed_and_staging() -> None:
    """T-AMR-2: both pick cells take the front box; invalid picks raise."""
    world = base_world()
    first, second = add_infeed_box(world, 2)
    world.amrs[0].x, world.amrs[0].y = 2, 5
    resolve_amr(world, 0, AMR_PICK)
    assert world.amrs[0].carrying == first
    assert world.infeed == [second]
    assert world.box(first).status == STATUS_CARRIED

    staged = add_staging_box(world, 1)[0]
    world.amrs[1].x, world.amrs[1].y = 16, 5
    resolve_amr(world, 1, AMR_PICK)
    assert world.amrs[1].carrying == staged
    assert world.staging == []


def test_invalid_pick_raises() -> None:
    world = base_world()
    with pytest.raises(SimulationError):
        resolve_amr(world, 0, AMR_PICK)
    add_infeed_box(world, 1)
    with pytest.raises(SimulationError):
        resolve_amr(world, 0, AMR_PICK)


def test_drop_onto_belt_and_shelf() -> None:
    """T-AMR-3: the two legal drops and the illegal combinations."""
    world = base_world()
    box_id = add_infeed_box(world, 1)[0]
    world.amrs[0].x, world.amrs[0].y = 3, 5
    world.amrs[0].carrying = box_id
    world.box(box_id).status = STATUS_CARRIED
    resolve_amr(world, 0, AMR_DROP)
    assert world.belts[0].slots[0] == box_id
    assert world.box(box_id).status == STATUS_ON_BELT
    assert world.counters.exit_supply == 1

    staged = add_staging_box(world, 1)[0]
    world.amrs[1].x, world.amrs[1].y = 17, 5
    world.amrs[1].carrying = staged
    world.box(staged).status = STATUS_CARRIED
    resolve_amr(world, 1, AMR_DROP)
    assert world.box(staged).status == STATUS_DELIVERED
    assert world.box(staged).delivered_tick == world.tick
    assert world.counters.delivered == 1


def test_illegal_drops_raise() -> None:
    world = base_world()
    box_id = add_infeed_box(world, 1)[0]
    world.amrs[0].carrying = box_id
    with pytest.raises(SimulationError):
        resolve_amr(world, 0, AMR_DROP)
    world.amrs[0].x, world.amrs[0].y = 3, 5
    world.belts[0].slots[0] = 99
    with pytest.raises(SimulationError):
        resolve_amr(world, 0, AMR_DROP)


def test_sequential_resolution_lower_id_wins() -> None:
    """T-AMR-4: the lower id takes the contested cell; the other is blocked."""
    world = base_world()
    world.amrs[0].x, world.amrs[0].y = 5, 6
    world.amrs[1].x, world.amrs[1].y = 5, 8
    resolve_amr(world, 0, AMR_DOWN)
    resolve_amr(world, 1, AMR_UP)
    assert (world.amrs[0].x, world.amrs[0].y) == (5, 7)
    assert (world.amrs[1].x, world.amrs[1].y) == (5, 8)
    assert world.counters.blocked_moves == 1


def test_sequential_resolution_can_follow_vacated_cell() -> None:
    world = base_world()
    world.amrs[0].x, world.amrs[0].y = 5, 7
    world.amrs[1].x, world.amrs[1].y = 5, 8
    resolve_amr(world, 0, AMR_UP)
    resolve_amr(world, 1, AMR_UP)
    assert (world.amrs[0].x, world.amrs[0].y) == (5, 6)
    assert (world.amrs[1].x, world.amrs[1].y) == (5, 7)
    assert world.counters.blocked_moves == 0


def test_unavailable_amr_does_nothing() -> None:
    """T-AMR-5: a forced NOOP leaves the AMR in place and costs nothing."""
    world = base_world()
    world.overlays.amr_unavail = 1
    mask_before = amr_mask(world, 0)
    resolve_amr(world, 0, AMR_NOOP)
    assert (world.amrs[0].x, world.amrs[0].y) == (2, 7)
    assert amr_mask(world, 0) == mask_before
    assert world.counters.invalid_actions == 0


def test_noop_never_raises() -> None:
    world = base_world()
    resolve_amr(world, 0, AMR_NOOP)
    resolve_amr(world, 1, AMR_NOOP)
    assert world.counters.blocked_moves == 0
