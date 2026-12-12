"""Breadth-first distance fields over standable cells (docs/08 section 2)."""

from __future__ import annotations

from collections import deque
from functools import lru_cache

from fleetforge.catalogue.entities import GRID_HEIGHT, GRID_WIDTH

Cell = tuple[int, int]
MOVE_ORDER = ((0, -1), (0, 1), (-1, 0), (1, 0))


def distance_field(goal: Cell, standable: frozenset[Cell]) -> dict[Cell, int]:
    """Distance in 4-neighbour moves from every reachable cell to ``goal``."""
    if goal not in standable:
        return {}
    distances: dict[Cell, int] = {goal: 0}
    queue: deque[Cell] = deque([goal])
    while queue:
        x, y = queue.popleft()
        distance = distances[(x, y)] + 1
        for dx, dy in MOVE_ORDER:
            cell = (x + dx, y + dy)
            if cell in map_bounds() and cell in standable and cell not in distances:
                distances[cell] = distance
                queue.append(cell)
    return distances


@lru_cache(maxsize=64)
def field_to(goal: Cell, standable: frozenset[Cell]) -> dict[Cell, int]:
    """Cached distance field to any cell, such as an AMR's own start bay."""
    return distance_field(goal, standable)


def map_bounds() -> frozenset[Cell]:
    """Every cell inside the grid."""
    return frozenset((x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT))


def next_move(field: dict[Cell, int], position: Cell, mask: list[bool]) -> int:
    """First mask-true neighbour that reduces the distance, in UP, DOWN, LEFT, RIGHT order."""
    current = field.get(position)
    if current is None or current == 0:
        return 0
    for code, (dx, dy) in enumerate(MOVE_ORDER, start=1):
        target = (position[0] + dx, position[1] + dy)
        if field.get(target) == current - 1 and mask[code]:
            return code
    return 0


def manhattan(first: Cell, second: Cell) -> int:
    """Manhattan distance between two cells."""
    return abs(first[0] - second[0]) + abs(first[1] - second[1])


__all__ = [
    "MOVE_ORDER",
    "distance_field",
    "field_to",
    "manhattan",
    "map_bounds",
    "next_move",
]
