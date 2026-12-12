"""T-TCK-1..5: tick order, determinism, truncation and invariants."""

from __future__ import annotations

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from tests.helpers import add_belt_box

from fleetforge.catalogue.entities import (
    AGENTS,
    AMR_DROP,
    AMR_PICK,
    AMR_RIGHT,
    AMR_UP,
    CLAW_ACQUIRING,
    CLAW_HOLDING,
    CLAW_PICK,
    CLAW_RELEASE,
    STATUS_ASSEMBLING,
    STATUS_CARRIED,
    STATUS_DELIVERED,
    STATUS_INFEED,
    STATUS_ON_BELT,
    STATUS_STAGING,
)
from fleetforge.errors import SimulationError
from fleetforge.rng import STREAM_CTRL, draw_mod
from fleetforge.scenario import load_scenario
from fleetforge.sim import Simulator
from fleetforge.world import check_invariants

NOOP = {"amr_0": 0, "amr_1": 0, "claw_0": 0}


def quiet_sim(**overrides):
    return Simulator(load_scenario("nominal", {"arrival_permille": 0, **overrides}))


def step_n(sim: Simulator, actions: dict[str, int], count: int) -> None:
    for _ in range(count):
        sim.step(actions)


def test_one_box_through_every_status() -> None:
    """T-TCK-1: a hand-scripted sequence delivers one box."""
    sim = quiet_sim()
    world = sim.world
    box_id = world.add_box(STATUS_INFEED, 0).id
    world.infeed.append(box_id)
    world.counters.bump("arrivals")
    world.counters.bump("admitted")

    sim.step({"amr_0": AMR_UP, "amr_1": 0, "claw_0": 0})
    sim.step({"amr_0": AMR_UP, "amr_1": 0, "claw_0": 0})
    sim.step({"amr_0": AMR_PICK, "amr_1": 0, "claw_0": 0})
    assert world.box(box_id).status == STATUS_CARRIED
    assert world.amrs[0].carrying == box_id
    sim.step({"amr_0": AMR_RIGHT, "amr_1": 0, "claw_0": 0})
    sim.step({"amr_0": AMR_DROP, "amr_1": 0, "claw_0": 0})
    assert world.box(box_id).status == STATUS_ON_BELT
    assert world.belts[0].slots[0] == box_id
    assert world.counters.exit_supply == 1

    step_n(sim, NOOP, 20)
    assert world.belts[1].slots[4] == box_id

    sim.step({"amr_0": 0, "amr_1": 0, "claw_0": CLAW_PICK})
    step_n(sim, NOOP, 2)
    assert world.claw.phase == CLAW_HOLDING
    assert world.claw.held_box == box_id
    assert world.counters.exit_transport == 1

    sim.step({"amr_0": 0, "amr_1": 0, "claw_0": CLAW_RELEASE})
    step_n(sim, NOOP, 4)
    assert world.box(box_id).status == STATUS_ASSEMBLING
    assert world.assembler == [box_id]
    assert world.counters.exit_transfer == 1

    # A second raw material joins the buffer; the assembler combines the pair at once.
    second = world.add_box(STATUS_ASSEMBLING, 1, material=(world.box(box_id).material + 1) % 3)
    world.assembler.append(second.id)
    world.counters.bump("arrivals")
    world.counters.bump("admitted")
    sim.step(NOOP)
    assert world.counters.combined == 1
    assert world.box(box_id).status == 9
    product_id = world.staging[0]
    assert world.box(product_id).status == STATUS_STAGING
    assert world.box(product_id).processed == 1

    sim.step({"amr_0": 0, "amr_1": AMR_UP, "claw_0": 0})
    sim.step({"amr_0": 0, "amr_1": AMR_UP, "claw_0": 0})
    sim.step({"amr_0": 0, "amr_1": AMR_PICK, "claw_0": 0})
    sim.step({"amr_0": 0, "amr_1": AMR_RIGHT, "claw_0": 0})
    sim.step({"amr_0": 0, "amr_1": AMR_DROP, "claw_0": 0})
    assert world.box(product_id).status == STATUS_DELIVERED
    assert world.box(product_id).delivered_tick == sim.tick - 1
    assert world.counters.delivered == 1
    assert world.shelf_stock() == 1
    assert check_invariants(world) == []


def test_masks_use_start_of_tick_and_demand_runs_before_amrs() -> None:
    """T-TCK-3: a box arriving this tick cannot be picked by the same tick's action."""
    sim = Simulator(load_scenario("nominal", {"arrival_permille": 1000}))
    world = sim.world
    world.amrs[0].x, world.amrs[0].y = 2, 5
    assert sim.masks()["amr_0"][5] is False
    result = sim.step({"amr_0": AMR_PICK, "amr_1": 0, "claw_0": 0})
    assert world.counters.arrivals == 1
    assert len(world.infeed) == 1
    assert world.amrs[0].carrying == -1
    assert result.valid["amr_0"] is False
    assert result.executed["amr_0"] == 0
    assert world.counters.invalid_actions == 1


def test_amrs_run_before_belts() -> None:
    """T-TCK-3: a box dropped onto belt A advances in the same tick."""
    sim = quiet_sim()
    world = sim.world
    box = world.add_box(STATUS_INFEED, 0)
    world.infeed.append(box.id)
    world.counters.bump("arrivals")
    world.counters.bump("admitted")
    world.amrs[0].x, world.amrs[0].y = 3, 5
    world.amrs[0].carrying = box.id
    world.box(box.id).status = STATUS_CARRIED
    world.belts[0].progress = 1000
    sim.step({"amr_0": AMR_DROP, "amr_1": 0, "claw_0": 0})
    assert world.belts[0].slots[1] == box.id
    assert world.belts[0].slots[0] == -1


def test_claw_runs_before_belts() -> None:
    """T-TCK-3: the belt moves the next box into the pick slot the same tick it is taken."""
    sim = quiet_sim()
    world = sim.world
    taken = add_belt_box(world, "belt_b", 4)
    behind = add_belt_box(world, "belt_b", 3)
    world.claw.phase = CLAW_ACQUIRING
    world.claw.timer = 1
    world.belts[1].progress = 1000
    sim.step(NOOP)
    assert world.claw.held_box == taken
    assert world.belts[1].slots[4] == behind


def test_determinism_double_run_and_snapshot() -> None:
    """T-TCK-4: identical inputs give identical hash series, also across snapshot."""
    scenario = load_scenario("compound_conveyor_claw", {"horizon": 200})
    actions = [
        {"amr_0": (tick % 5) + 1, "amr_1": (tick % 3), "claw_0": tick % 3} for tick in range(100)
    ]
    first = Simulator(scenario)
    second = Simulator(scenario)
    for action in actions[:50]:
        first.step(action)
        second.step(action)
    snapshot = first.snapshot()
    continued_first = []
    continued_second = []
    for action in actions[50:]:
        first.step(action)
        second.step(action)
        continued_first.append(first.state_hash())
        continued_second.append(second.state_hash())
    assert continued_first == continued_second
    first.restore(snapshot)
    restored = []
    for action in actions[50:]:
        first.step(action)
        restored.append(first.state_hash())
    assert restored == continued_second


def test_truncation_at_horizon() -> None:
    """T-TCK-5: truncation at the horizon and no stepping afterwards."""
    sim = Simulator(load_scenario("nominal", {"horizon": 100, "arrival_permille": 0}))
    for _ in range(99):
        result = sim.step(NOOP)
        assert result.truncated is False
    result = sim.step(NOOP)
    assert result.truncated is True
    assert sim.tick == 100
    with pytest.raises(SimulationError):
        sim.step(NOOP)


@pytest.mark.slow
@pytest.mark.timeout(1800)
@settings(max_examples=200, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(seed=st.integers(min_value=0, max_value=10**9))
def test_property_random_valid_actions(seed: int) -> None:
    """T-TCK-2: 200 random valid action sequences keep every invariant."""
    sim = Simulator(load_scenario("nominal"))
    for tick in range(600):
        masks = sim.masks()
        actions = {}
        for index, agent in enumerate(AGENTS):
            valid = [code for code, allowed in enumerate(masks[agent]) if allowed]
            actions[agent] = valid[draw_mod(seed, STREAM_CTRL, len(valid), index, tick)]
        sim.step(actions)
        assert check_invariants(sim.world) == [], f"seed {seed} tick {tick}"
