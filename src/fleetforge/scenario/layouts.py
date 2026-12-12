"""Data-driven floor layouts (docs/04 sections 1 and 2).

A layout describes where the stations, conveyor paths, obstacles and agent starts are. The
simulation rules never read coordinates from the catalogue: they read the layout carried by the
world, so a second layout can reuse the same dynamics unchanged.

This module holds the model and the built-in registry. Validation lives in
``layout_validation`` and serialization in ``layout_payload``; both are re-exported here so the
rest of the code keeps one import site.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from fleetforge.catalogue.entities import (
    AMR_START,
    BELT_A_CELLS,
    BELT_B_CELLS,
    BELT_LOAD,
    CLAW_BASE,
    GRID_HEIGHT,
    GRID_WIDTH,
    INFEED_BUFFER,
    INFEED_PICK,
    LAYOUT_ID,
    OBSTACLES,
    SHELF_CELLS,
    SHELF_DROP,
    STAGING_CELL,
    STAGING_PICK,
)
from fleetforge.catalogue.targets import TargetSpace
from fleetforge.errors import ScenarioError
from fleetforge.scenario.layout_validation import MAX_BELT_PATH, PROP_KINDS, validate_layout

Cell = tuple[int, int]


@dataclass(frozen=True, slots=True)
class BeltSpec:
    """One conveyor line: an ordered cell path plus the line that feeds it."""

    id: str
    path: tuple[Cell, ...]
    receives_from: str | None = None


@dataclass(frozen=True, slots=True)
class LayoutSpec:
    """Every cell the simulation needs to know about."""

    id: str
    width: int
    height: int
    infeed_buffer: Cell
    infeed_pick: Cell
    belt_loads: tuple[Cell, ...]
    belts: tuple[BeltSpec, ...]
    claw_base: Cell
    staging: Cell
    staging_pick: Cell
    shelf_drop: Cell
    shelf: tuple[Cell, ...]
    obstacles: tuple[Cell, ...]
    amr_starts: tuple[Cell, ...]
    props: tuple[tuple[str, Cell], ...] = ()
    infeed_picks: tuple[Cell, ...] = ()
    staging_picks: tuple[Cell, ...] = ()
    extra_shelf_drops: tuple[Cell, ...] = ()
    _blocked: frozenset[Cell] = field(init=False, repr=False, compare=False, default=frozenset())

    def __post_init__(self) -> None:
        """Derive the immutable blocked-cell set once per layout, not once per query."""
        object.__setattr__(
            self,
            "_blocked",
            frozenset(
                {
                    self.infeed_buffer,
                    *(cell for belt in self.belts for cell in belt.path),
                    self.claw_base,
                    self.staging,
                    *self.shelf,
                    *self.obstacles,
                    *(cell for _, cell in self.props),
                }
            ),
        )

    def blocked(self) -> frozenset[Cell]:
        """Cells an AMR may never enter (precomputed in ``__post_init__``).

        An offload pad is standable: an AMR must stand on it to deliver (docs/04 section 2.1).
        Listing the extra pads here made them unreachable, so the second pad of a plant could
        never be used and its distance field was empty.
        """
        return self._blocked

    def target_space(self) -> TargetSpace:
        """Event target space of this layout: one target per line, then claw, AMRs, demand."""
        return TargetSpace(len(self.belts), len(self.amr_starts))

    def in_grid(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def standable(self, x: int, y: int) -> bool:
        """True when an AMR may occupy the cell."""
        return self.in_grid(x, y) and (x, y) not in self.blocked()

    def belt(self, index: int) -> BeltSpec:
        return self.belts[index]

    def pick_cells(self) -> tuple[Cell, ...]:
        """One infeed pickup cell per supply lane, primary first."""
        return (self.infeed_pick, *self.infeed_picks)

    def shelf_drops(self) -> tuple[Cell, ...]:
        """Every offload pad: products dropped on any of them reach the same shelf."""
        return (self.shelf_drop, *self.extra_shelf_drops)

    def staging_pick_cells(self) -> tuple[Cell, ...]:
        """One staging pickup cell per takeaway post, primary first."""
        return (self.staging_pick, *self.staging_picks)

    @property
    def belt_load(self) -> Cell:
        """The supply cell of the first line."""
        return self.belt_loads[0]

    def load_index(self, cell: Cell) -> int:
        """Index of the conveyor line loaded from ``cell``, or -1."""
        try:
            return self.belt_loads.index(cell)
        except ValueError:
            return -1

    def belt_index(self, belt_id: str) -> int:
        for index, belt in enumerate(self.belts):
            if belt.id == belt_id:
                return index
        raise ScenarioError(f"unknown belt {belt_id!r}", path="layout.belts", rule="belt-id")

    def claw_pick(self) -> Cell:
        """The cell the claw takes boxes from: the end of the last conveyor."""
        return self.belts[-1].path[-1]

    def claw_pick_slot(self) -> int:
        return len(self.belts[-1].path) - 1


DEFAULT_LAYOUT = LayoutSpec(
    id=LAYOUT_ID,
    width=GRID_WIDTH,
    height=GRID_HEIGHT,
    infeed_buffer=INFEED_BUFFER,
    infeed_pick=INFEED_PICK,
    belt_loads=(BELT_LOAD,),
    belts=(
        BeltSpec(id="belt_0", path=BELT_A_CELLS, receives_from=None),
        BeltSpec(id="belt_1", path=BELT_B_CELLS, receives_from="belt_0"),
    ),
    claw_base=CLAW_BASE,
    staging=STAGING_CELL,
    staging_pick=STAGING_PICK,
    shelf_drop=SHELF_DROP,
    shelf=SHELF_CELLS,
    obstacles=OBSTACLES,
    amr_starts=AMR_START,
)

LAYOUTS: dict[str, LayoutSpec] = {LAYOUT_ID: DEFAULT_LAYOUT}


def layout_for(layout_id: str) -> LayoutSpec:
    """Built-in layout by id."""
    layout = LAYOUTS.get(layout_id)
    if layout is None:
        known = ", ".join(sorted(LAYOUTS)) or "none"
        raise ScenarioError(f"unknown layout {layout_id!r} (known: {known})", path="layout")
    return layout


__all__ = [
    "Cell",
    "DEFAULT_LAYOUT",
    "LAYOUTS",
    "MAX_BELT_PATH",
    "PROP_KINDS",
    "BeltSpec",
    "LayoutSpec",
    "layout_for",
    "layout_from_dict",
    "layout_to_dict",
    "register_episode_layout",
    "register_layout",
    "validate_layout",
]


from fleetforge.scenario.layout_payload import (  # noqa: E402
    layout_from_dict,
    layout_to_dict,
    register_episode_layout,
    register_layout,
)
from fleetforge.scenario.plants import PLANT_LAYOUTS  # noqa: E402

LAYOUTS.update(PLANT_LAYOUTS)
