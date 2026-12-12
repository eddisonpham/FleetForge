"""Station allocation: one post per robot, so the whole crew has a job (docs/08 section 2.1).

A plant has one supplier post per supply lane and one takeaway post per staging pickup cell. The
old roster gave the posts to the lowest agent indices and parked every other robot on its start
cell for the whole shift: measured on `plant_hub`, four of six robots never moved in 400 ticks.

This module assigns the posts to the crew:

* post ``k`` is worked by agent ``k``;
* the extra staging pickup cells and offload pads are real posts, so a plant with several takeaway
  cells uses several robots at once instead of one;
* a robot above the post count owns nothing, so it waits on its start bay and never squats a
  station cell or a corridor.

Posts are assigned from the agent index alone, so the roster is deterministic and needs no world
state (invariant P1).
"""

from __future__ import annotations

from dataclasses import dataclass

from fleetforge.controllers.base import Cell, StaticMap
from fleetforge.controllers.pathfinding import manhattan

SUPPLY = 0
TAKE = 1


@dataclass(frozen=True, slots=True)
class Station:
    """One post an AMR can work: where it picks and where it drops."""

    kind: int
    pickup: str
    drop: str


def stations(static_map: StaticMap) -> tuple[Station, ...]:
    """Every post of a floor: one supplier per lane, then one taker per staging pickup."""
    lanes = tuple(Station(SUPPLY, pickup, drop) for pickup, drop in static_map.lanes)
    takers = tuple(
        Station(TAKE, pickup, static_map.pads[index % len(static_map.pads)])
        for index, pickup in enumerate(static_map.staging)
    )
    return (*lanes, *takers)


def post_of(index: int, posts: int) -> int | None:
    """Post slot this agent works, or ``None`` when the crew is larger than the floor."""
    return index if 0 <= index < posts else None


def roster(static_map: StaticMap) -> dict[int, Station]:
    """Which agent works which post: the nearest start cell takes the post.

    Handing out posts by index alone sent robots across the whole floor to a station another
    robot started beside, and the crews met head-on in the corridors. A greedy match on distance
    is a pure function of the static map, so every robot computes the same roster without
    talking to anyone (invariant P1).
    """
    pool = stations(static_map)
    free = list(range(len(pool)))
    chosen: dict[int, Station] = {}
    for index, start in enumerate(static_map.starts):
        if not free:
            break
        best = min(free, key=lambda slot: (_distance(static_map, start, pool[slot]), slot))
        free.remove(best)
        chosen[index] = pool[best]
    return chosen


def _distance(static_map: StaticMap, start: Cell, post: Station) -> int:
    """Walking distance from a start cell to the post's pickup cell."""
    return manhattan(start, static_map.goal_cell(post.pickup))


def post_for(static_map: StaticMap, index: int) -> Station | None:
    """The post one agent index works on this floor, or ``None`` for the spare crew."""
    return roster(static_map).get(index)


__all__ = ["SUPPLY", "TAKE", "Station", "post_for", "post_of", "roster", "stations"]
