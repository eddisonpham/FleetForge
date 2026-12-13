"""Demand: keyed arrival draws and spawn admission (docs/04 section 5).

A floor may have several package spawn points. Each arrival goes to the next point in turn, so
two lanes fill evenly, and a full point only rejects its own arrival; the other point keeps
working.
"""

from __future__ import annotations

from fleetforge.catalogue.entities import SPAWN_CAPACITY, STATUS_INFEED
from fleetforge.catalogue.materials import balanced_material
from fleetforge.rng import STREAM_DEMAND, draw_mod
from fleetforge.scenario.models import Scenario
from fleetforge.world.state import World


def arrival_probability(world: World, scenario: Scenario) -> int:
    """Current arrival probability in permille, multiplied by the demand overlay, capped."""
    probability = scenario.arrival_permille * world.overlays.demand_mult // 1000
    return min(probability, 1000)


def apply_demand(world: World, scenario: Scenario, world_seed: int) -> int:
    """Run one tick of demand. Returns the admitted box id, or -1."""
    probability = arrival_probability(world, scenario)
    roll = draw_mod(world_seed, STREAM_DEMAND, 1000, world.tick)
    if roll >= probability:
        return -1
    world.counters.bump("arrivals")
    spawn = world.counters.arrivals % len(world.infeed_buffers)
    queue = world.infeed_buffers[spawn]
    if len(queue) >= SPAWN_CAPACITY:
        world.counters.bump("rejected")
        return -1
    box = world.add_box(
        STATUS_INFEED,
        world.tick,
        material=balanced_material(world.counters.admitted),
    )
    queue.append(box.id)
    world.counters.bump("admitted")
    return box.id


__all__ = ["apply_demand", "arrival_probability"]
