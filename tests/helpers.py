"""Compact world builders shared by contract tests (docs/12 section 1)."""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    STATUS_INFEED,
    STATUS_ON_BELT,
    STATUS_STAGING,
)
from fleetforge.scenario import load_scenario
from fleetforge.world.build import build_initial_world, empty_world
from fleetforge.world.state import World


def nominal_world() -> World:
    """The tick-0 world of the nominal preset."""
    return build_initial_world(load_scenario("nominal"))


def base_world() -> World:
    """A neutral world with no boxes and AMRs at their start cells."""
    return empty_world()


def add_infeed_box(world: World, count: int = 1) -> list[int]:
    """Append boxes to the infeed, keeping counters consistent."""
    ids = []
    for _ in range(count):
        box = world.add_box(STATUS_INFEED, world.tick)
        world.infeed.append(box.id)
        world.counters.bump("arrivals")
        world.counters.bump("admitted")
        ids.append(box.id)
    return ids


def add_staging_box(world: World, count: int = 1) -> list[int]:
    """Append processed boxes to staging."""
    ids = []
    for _ in range(count):
        box = world.add_box(STATUS_STAGING, world.tick, processed=1)
        world.staging.append(box.id)
        world.counters.bump("arrivals")
        world.counters.bump("admitted")
        world.counters.bump("exit_supply")
        world.counters.bump("exit_transport")
        world.counters.bump("exit_transfer")
        ids.append(box.id)
    return ids


def belt_index(world: World, line: str | int) -> int:
    """Index of a conveyor line given its position, layout id or legacy A/B name."""
    if isinstance(line, int):
        return line
    if line in ("belt_a", "belt_b"):
        return 0 if line == "belt_a" else 1
    for index, spec in enumerate(world.layout.belts):
        if spec.id == line:
            return index
    return int(line.rsplit("_", 1)[-1])


def add_belt_box(world: World, belt: str | int, slot: int, processed: int = 0) -> int:
    """Place a new box in a belt slot."""
    box = world.add_box(STATUS_ON_BELT, world.tick, processed=processed)
    index = belt_index(world, belt)
    target = world.belts[index]
    if target.slots[slot] != -1:
        raise AssertionError(f"belt {index} slot {slot} already occupied")
    target.slots[slot] = box.id
    world.counters.bump("arrivals")
    world.counters.bump("admitted")
    world.counters.bump("exit_supply")
    return box.id


def add_everything_world() -> World:
    """One box in each container, for invariant and hash tests."""
    world = empty_world()
    add_infeed_box(world, 1)
    add_staging_box(world, 1)
    add_belt_box(world, "belt_a", 0)
    add_belt_box(world, "belt_b", 4)
    return world
