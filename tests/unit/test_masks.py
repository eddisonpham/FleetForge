"""T-MSK-1..3: mask tables, sanitizing and mask independence from events."""

from __future__ import annotations

from tests.helpers import add_infeed_box, add_staging_box, base_world

from fleetforge.catalogue.entities import STATUS_CARRIED
from fleetforge.dynamics.masks import amr_mask, claw_mask, masks
from fleetforge.dynamics.tick import sanitize


def test_initial_masks() -> None:
    """T-MSK-1: documented masks on the initial world."""
    world = base_world()
    assert amr_mask(world, 0) == [True, True, True, True, True, False, False]
    assert amr_mask(world, 1) == [True, True, True, True, True, False, False]
    assert claw_mask(world) == [True, False, False]


def test_pick_and_drop_masks() -> None:
    """T-MSK-1: pick and drop depend on cell, capacity and payload state."""
    world = base_world()
    box_id = add_infeed_box(world, 1)[0]
    world.amrs[0].x, world.amrs[0].y = 2, 5
    assert amr_mask(world, 0)[5] is True
    world.infeed.clear()
    assert amr_mask(world, 0)[5] is False

    world.amrs[0].x, world.amrs[0].y = 3, 5
    world.amrs[0].carrying = box_id
    world.box(box_id).status = STATUS_CARRIED
    assert amr_mask(world, 0)[6] is True
    world.belts[0].slots[0] = 0
    assert amr_mask(world, 0)[6] is False

    staged = add_staging_box(world, 1)[0]
    world.amrs[1].x, world.amrs[1].y = 17, 5
    world.amrs[1].carrying = staged
    world.box(staged).status = STATUS_CARRIED
    assert amr_mask(world, 1)[6] is True


def test_move_masks_respect_obstacles_and_peers() -> None:
    world = base_world()
    world.amrs[0].x, world.amrs[0].y = 7, 7
    assert amr_mask(world, 0)[2] is False
    world.amrs[0].x, world.amrs[0].y = 0, 0
    assert amr_mask(world, 0)[1] is False
    assert amr_mask(world, 0)[3] is False
    world.amrs[0].x, world.amrs[0].y = 3, 5
    world.amrs[1].x, world.amrs[1].y = 4, 5
    assert amr_mask(world, 0)[4] is False


def test_invalid_action_is_noop_with_penalty() -> None:
    """T-MSK-2: an invalid action becomes NOOP, counts and penalizes only that agent."""
    world = base_world()
    executed, valid, penalized = sanitize(world, {"amr_0": 5, "amr_1": 0, "claw_0": 0})
    assert executed == [0, 0, 0]
    assert valid == [False, True, True]
    assert penalized == [True, False, False]


def test_out_of_range_action_is_invalid() -> None:
    world = base_world()
    executed, valid, penalized = sanitize(world, {"amr_0": 99, "amr_1": -3, "claw_0": 5})
    assert executed == [0, 0, 0]
    assert valid == [False, False, False]
    assert penalized == [True, True, True]


def test_unavailable_amr_is_forced_noop_without_penalty() -> None:
    world = base_world()
    world.overlays.amr_unavail = 1
    executed, valid, penalized = sanitize(world, {"amr_0": 1, "amr_1": 0, "claw_0": 0})
    assert executed[0] == 0
    assert valid[0] is True
    assert penalized[0] is False


def test_masks_ignore_overlays() -> None:
    """T-MSK-3: active events never change masks."""
    world = base_world()
    baseline = masks(world)
    world.overlays.grasp_fail = 900
    world.overlays.payload_drop = 900
    world.overlays.demand_mult = 3000
    world.overlays.sensor_mask = 7
    world.overlays.amr_unavail = 3
    assert masks(world) == baseline
