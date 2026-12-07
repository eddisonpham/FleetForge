"""T-RWD-1: reward components and scalars."""

from __future__ import annotations

from tests.helpers import add_belt_box, add_infeed_box, add_staging_box, base_world

from fleetforge.dynamics.rewards import queue_size, reward_components, scalars

ZERO = dict.fromkeys(("arrivals", "admitted", "rejected", "delivered", "dropped"), 0)


def test_queue_penalty_counts_every_container() -> None:
    world = base_world()
    add_infeed_box(world, 2)
    add_belt_box(world, "belt_a", 0)
    add_belt_box(world, "belt_b", 3)
    add_staging_box(world, 1)
    assert queue_size(world) == 5
    components = reward_components(world, ZERO, [False, False, False])
    assert components[0] == [0, 0, 0, -10, 0]
    assert components[1] == [0, 0, 0, -10, 0]
    assert components[2] == [0, 0, 0, -10, 0]


def test_delivered_rejected_dropped_components() -> None:
    world = base_world()
    before = ZERO
    world.counters.delivered = 2
    world.counters.rejected = 1
    world.counters.dropped = 1
    components = reward_components(world, before, [False, False, False])
    assert components[0] == [2000, -500, -1000, 0, 0]


def test_agent_component_is_per_agent() -> None:
    world = base_world()
    components = reward_components(world, ZERO, [True, False, True])
    assert components[0][4] == -10
    assert components[1][4] == 0
    assert components[2][4] == -10


def test_scalar_is_sum_of_components() -> None:
    world = base_world()
    add_infeed_box(world, 1)
    world.counters.delivered = 1
    components = reward_components(world, ZERO, [True, False, False])
    assert scalars(components) == [sum(row) for row in components]
    assert scalars(components)[0] == 1000 - 2 - 10
