"""Controller contract and the shared static map (docs/08 section 1 and 2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

from fleetforge.catalogue.entities import CLAW_PICK, CLAW_RELEASE
from fleetforge.controllers.pathfinding import distance_field, manhattan, next_move
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, LayoutSpec

Cell = tuple[int, int]
STALL_TICKS = 3
SIDESTEP_CODES = (1, 2, 3, 4)


def sidestep(mask: list[bool], offset: int = 0) -> int:
    """First legal move in UP, DOWN, LEFT, RIGHT order; used only to break a stall.

    ``offset`` rotates that order per robot. Two robots that block each other in a one-cell gap
    mirror the same sidestep forever when both start from the same direction; a different start
    per agent index breaks the symmetry and the deadlock with it.
    """
    for step in range(len(SIDESTEP_CODES)):
        code = 1 + (offset + step) % len(SIDESTEP_CODES)
        if mask[code]:
            return code
    return 0


def supply_goals(layout: LayoutSpec) -> tuple[str, ...]:
    """Goal name of every load cell, in line order."""
    return tuple(f"belt_load_{index}" for index in range(len(layout.belt_loads)))


def pickup_goals(layout: LayoutSpec) -> tuple[str, ...]:
    """Goal name of every infeed pickup cell, one per supply lane."""
    return tuple(f"infeed_pick_{index}" for index in range(len(layout.pick_cells())))


def goal_cells(layout: LayoutSpec) -> dict[str, Cell]:
    """Named goal cells: one pickup and one load goal per lane, the stations, every pad."""
    goals = {
        "infeed_pick": layout.infeed_pick,
        "staging_pick": layout.staging_pick,
        "shelf_drop": layout.shelf_drop,
    }
    for index, cell in enumerate(layout.pick_cells()):
        goals[f"infeed_pick_{index}"] = cell
    for index, cell in enumerate(layout.belt_loads):
        goals[f"belt_load_{index}"] = cell
    for index, cell in enumerate(layout.shelf_drops()):
        goals[f"shelf_drop_{index}"] = cell
    for index, cell in enumerate(layout.staging_pick_cells()):
        goals[f"staging_pick_{index}"] = cell
    for index, cell in enumerate(layout.amr_starts):
        goals[f"start_{index}"] = cell
    goals["belt_load"] = layout.belt_loads[0]
    return goals


def staging_goals(layout: LayoutSpec) -> tuple[str, ...]:
    """Goal name of every staging pickup cell, one per takeaway post."""
    return tuple(f"staging_pick_{index}" for index in range(len(layout.staging_pick_cells())))


def pad_goals(layout: LayoutSpec) -> tuple[str, ...]:
    """Goal name of every offload pad, primary first (docs/04 section 2.1)."""
    return tuple(f"shelf_drop_{index}" for index in range(len(layout.shelf_drops())))


GOAL_CELLS: dict[str, Cell] = goal_cells(DEFAULT_LAYOUT)


@dataclass(frozen=True, slots=True)
class StaticMap:
    """Static navigation data: standable cells, one distance field and one cell per goal."""

    standable: frozenset[Cell]
    fields: dict[str, dict[Cell, int]]
    goals: dict[str, Cell] = field(default_factory=dict)
    size: int = 0
    supply: tuple[str, ...] = ()
    pickups: tuple[str, ...] = ()
    pads: tuple[str, ...] = ()
    staging: tuple[str, ...] = ()
    starts: tuple[Cell, ...] = ()

    @property
    def lanes(self) -> tuple[tuple[str, str], ...]:
        """Pair every load goal with a pickup goal, sharing pickups when lanes outnumber them."""
        if not self.pickups:
            return ()
        return tuple(
            (self.pickups[index % len(self.pickups)], drop)
            for index, drop in enumerate(self.supply)
        )

    def nearest_pad(self, position: Cell) -> str:
        """The offload pad closest to ``position`` (the primary pad on a tie)."""
        return min(
            self.pads,
            key=lambda goal: (self.distance(goal, position), self.pads.index(goal)),
        )

    def field(self, goal: str) -> dict[Cell, int]:
        return self.fields[goal]

    def goal_cell(self, goal: str) -> Cell:
        """The layout cell a goal name refers to."""
        return self.goals[goal]

    def distance(self, goal: str, position: Cell) -> int:
        return self.fields[goal].get(position, self.size)

    def step_toward(self, goal: str, position: Cell, mask: list[bool]) -> int:
        return next_move(self.fields[goal], position, mask)


@lru_cache(maxsize=8)
def static_map_for(layout: LayoutSpec) -> StaticMap:
    """Navigation map for one layout, computed once per process."""
    cells = frozenset(
        (x, y) for x in range(layout.width) for y in range(layout.height) if layout.standable(x, y)
    )
    goals = goal_cells(layout)
    fields = {name: distance_field(cell, cells) for name, cell in goals.items()}
    return StaticMap(
        standable=cells,
        fields=fields,
        goals=goals,
        size=layout.width * layout.height,
        supply=supply_goals(layout),
        pickups=pickup_goals(layout),
        pads=pad_goals(layout),
        staging=staging_goals(layout),
        starts=tuple(layout.amr_starts),
    )


def default_static_map() -> StaticMap:
    """The default_workflow map."""
    return static_map_for(DEFAULT_LAYOUT)


class Controller:
    """Base class: an agent id, a static map, a seed and an action source tag."""

    id = "base"
    source = "scripted"

    def __init__(self, agent_id: str, static_map: StaticMap, seed: int) -> None:
        self.agent_id = agent_id
        self.static_map = static_map
        self.seed = seed
        self.agent_index = -1 if agent_id.startswith("claw_") else int(agent_id.split("_", 1)[1])
        self.fleet_size = 0
        self.stalled = 0

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        raise NotImplementedError

    def reset(self) -> None:
        """Clear any episode state."""
        self.stalled = 0

    def nearest_supply(self, position: Cell) -> str:
        """The load goal closest to ``position`` (the first line on a tie)."""
        return min(
            self.static_map.supply,
            key=lambda goal: (
                self.static_map.distance(goal, position),
                self.static_map.supply.index(goal),
            ),
        )

    def travel(self, goal: str, position: Cell, mask: list[bool]) -> int:
        """Step toward a goal; queue at a busy station instead of wandering away from it.

        Waiting one cell from the station is a queue, not a stall, so it does not trigger the
        sidestep that used to send a robot into a corridor and jam the crew behind it. The
        sidestep still runs when the goal is far away and the way is blocked.
        """
        action = self.static_map.step_toward(goal, position, mask)
        if action:
            self.stalled = 0
            return action
        if manhattan(position, self.static_map.goal_cell(goal)) <= 1:
            self.stalled = 0
            return 0
        self.stalled += 1
        if self.stalled < STALL_TICKS:
            return 0
        self.stalled = 0
        return sidestep(mask)

    def advance(self, goal: str, position: Cell, mask: list[bool], carrying: int) -> int:
        """Move toward a goal, sidestepping after a stall instead of freezing the floor.

        A carrier whose drop is masked (a full belt slot, an occupied shelf drop) or an empty
        AMR that cannot reach its goal would otherwise hold its cell forever, and on every
        plant those cells sit on the only corridor. Waiting on a pickup cell for stock is not
        a stall and never triggers a sidestep.
        """
        action = self.static_map.step_toward(goal, position, mask)
        if action:
            self.stalled = 0
            return action
        if not carrying and position == self.static_map.goal_cell(goal):
            self.stalled = 0
            return 0
        self.stalled += 1
        if self.stalled < STALL_TICKS:
            return 0
        self.stalled = 0
        return sidestep(mask)

    def pad_goal(self, position: Cell) -> str:
        """The nearest offload pad, so a carrier never queues on one pad only."""
        return self.static_map.nearest_pad(position)

    def _claw_action(self, mask: list[bool]) -> int:
        if len(mask) > CLAW_PICK and mask[CLAW_PICK]:
            return CLAW_PICK
        if len(mask) > CLAW_RELEASE and mask[CLAW_RELEASE]:
            return CLAW_RELEASE
        return 0


__all__ = [
    "Controller",
    "GOAL_CELLS",
    "SIDESTEP_CODES",
    "STALL_TICKS",
    "StaticMap",
    "default_static_map",
    "goal_cells",
    "pad_goals",
    "pickup_goals",
    "staging_goals",
    "sidestep",
    "static_map_for",
    "supply_goals",
]
