"""T-DEM-1/2: arrival draws, surge multiplier, cap and rejection."""

from __future__ import annotations

from fleetforge.catalogue.entities import INFEED_CAPACITY
from fleetforge.dynamics.demand import apply_demand, arrival_probability
from fleetforge.scenario import load_scenario
from fleetforge.world.build import empty_world

SCENARIO = load_scenario("nominal")


def test_arrival_rate_is_consistent() -> None:
    """T-DEM-1: 100 seeds x 600 ticks is within 4 standard deviations."""
    total = 0
    seeds = 100
    ticks = 600
    for seed in range(seeds):
        world = empty_world()
        for tick in range(ticks):
            world.tick = tick
            apply_demand(world, SCENARIO, seed)
            world.infeed.clear()
        total += world.counters.arrivals
    expected = seeds * ticks * 90 / 1000
    std = (seeds * ticks * 0.09 * 0.91) ** 0.5
    assert abs(total - expected) < 4 * std, f"got {total}, expected {expected}"


def test_surge_multiplier_scales_rate() -> None:
    """T-DEM-1: a 2000 permille multiplier doubles the probability."""
    world = empty_world()
    world.overlays.demand_mult = 2000
    assert arrival_probability(world, SCENARIO) == 180
    total = 0
    for seed in range(40):
        world = empty_world()
        world.overlays.demand_mult = 2000
        for tick in range(600):
            world.tick = tick
            apply_demand(world, SCENARIO, seed)
            world.infeed.clear()
        total += world.counters.arrivals
    expected = 40 * 600 * 0.18
    std = (40 * 600 * 0.18 * 0.82) ** 0.5
    assert abs(total - expected) < 4 * std


def test_probability_capped_at_1000() -> None:
    """T-DEM-1: every tick admits when the capped probability is 1000."""
    scenario = load_scenario("nominal", {"arrival_permille": 1000})
    world = empty_world()
    world.overlays.demand_mult = 5000
    assert arrival_probability(world, scenario) == 1000
    for tick in range(50):
        world.tick = tick
        apply_demand(world, scenario, 7)
        world.infeed.clear()
    assert world.counters.arrivals == 50


def test_full_infeed_rejects_without_id() -> None:
    """T-DEM-2: a full infeed rejects, counts and assigns no box id."""
    scenario = load_scenario("nominal", {"arrival_permille": 1000})
    world = empty_world()
    for tick in range(INFEED_CAPACITY):
        world.tick = tick
        apply_demand(world, scenario, 0)
    assert len(world.infeed) == INFEED_CAPACITY
    assert len(world.boxes) == INFEED_CAPACITY
    world.tick = 10
    box_id = apply_demand(world, scenario, 0)
    assert box_id == -1
    assert world.counters.rejected == 1
    assert world.counters.arrivals == INFEED_CAPACITY + 1
    assert world.counters.admitted == INFEED_CAPACITY
    assert len(world.boxes) == INFEED_CAPACITY


def test_zero_probability_never_arrives() -> None:
    scenario = load_scenario("nominal", {"arrival_permille": 0})
    world = empty_world()
    for tick in range(100):
        world.tick = tick
        apply_demand(world, scenario, 3)
    assert world.counters.arrivals == 0
