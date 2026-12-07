"""Controller contract and the shared static map (docs/08 section 1 and 2)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from fleetforge.catalogue.entities import (
    BELT_LOAD,
    CLAW_PICK,
    CLAW_RELEASE,
    GRID_HEIGHT,
    GRID_WIDTH,
    INFEED_PICK,
    SHELF_DROP,
    STAGING_PICK,
    standable,
)
from fleetforge.controllers.pathfinding import distance_field, next_move

Cell = tuple[int, int]
GOAL_CELLS: dict[str, Cell] = {
    "infeed_pick": INFEED_PICK,
    "belt_load": BELT_LOAD,
    "staging_pick": STAGING_PICK,
    "shelf_drop": SHELF_DROP,
}


@dataclass(frozen=True, slots=True)
class StaticMap:
    """Static navigation data: standable cells and one distance field per goal."""

    standable: frozenset[Cell]
    fields: dict[str, dict[Cell, int]]

    def field(self, goal: str) -> dict[Cell, int]:
        return self.fields[goal]

    def distance(self, goal: str, position: Cell) -> int:
        return self.fields[goal].get(position, GRID_WIDTH * GRID_HEIGHT)

    def step_toward(self, goal: str, position: Cell, mask: list[bool]) -> int:
        return next_move(self.fields[goal], position, mask)


@lru_cache(maxsize=1)
def default_static_map() -> StaticMap:
    """The default_workflow map; computed once per process."""
    cells = frozenset(
        (x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT) if standable(x, y)
    )
    fields = {name: distance_field(cell, cells) for name, cell in GOAL_CELLS.items()}
    return StaticMap(standable=cells, fields=fields)


class Controller:
    """Base class: an agent id, a static map, a seed and an action source tag."""

    id = "base"
    source = "scripted"

    def __init__(self, agent_id: str, static_map: StaticMap, seed: int) -> None:
        self.agent_id = agent_id
        self.static_map = static_map
        self.seed = seed
        self.agent_index = {"amr_0": 0, "amr_1": 1, "claw_0": 2}[agent_id]

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        raise NotImplementedError

    def reset(self) -> None:
        """Clear any episode state."""

    def _claw_action(self, mask: list[bool]) -> int:
        if len(mask) > CLAW_PICK and mask[CLAW_PICK]:
            return CLAW_PICK
        if len(mask) > CLAW_RELEASE and mask[CLAW_RELEASE]:
            return CLAW_RELEASE
        return 0


__all__ = ["Controller", "GOAL_CELLS", "StaticMap", "default_static_map"]
