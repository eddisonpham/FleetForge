"""Floor layouts: the model and the built-in registry (docs/04 sections 1 and 2).

Rules read coordinates from the world's layout, never from the catalogue. Validation lives in
``layout_validation`` and serialization in ``layout_payload``; both are re-exported here.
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
    """One conveyor line: an ordered cell path plus the lines that feed it.

    ``receives_from`` is the primary upstream line. ``merge_from`` lists further upstream lines;
    a box enters the entry slot only when it is free, so two lines that meet never overlap.
    """

    id: str
    path: tuple[Cell, ...]
    receives_from: str | None = None
    merge_from: tuple[str, ...] = ()

    def sources(self) -> tuple[str, ...]:
        """Every upstream line of this line, primary first."""
        primary = () if self.receives_from is None else (self.receives_from,)
        return primary + tuple(self.merge_from)


@dataclass(frozen=True, slots=True)
class ClawSpec:
    """One claw station and the conveyor line it unloads."""

    id: str
    base: Cell
    belt_index: int


@dataclass(frozen=True, slots=True)
class ProcessorSpec:
    """A refining machine on one conveyor cell: it turns a raw box into a finished product."""

    id: str
    cell: Cell
    belt_index: int
    ticks: int = 8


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
    extra_infeeds: tuple[Cell, ...] = ()
    extra_claws: tuple[ClawSpec, ...] = ()
    processors: tuple[ProcessorSpec, ...] = ()
    claw_belt: int | None = None
    # "sequential" (default, docs/04 section 5) or "simultaneous" (one joint AMR step per tick).
    amr_resolution: str = "sequential"
    _blocked: frozenset[Cell] = field(init=False, repr=False, compare=False, default=frozenset())

    def __post_init__(self) -> None:
        """Derive the immutable blocked-cell set once per layout, not once per query."""
        object.__setattr__(
            self,
            "_blocked",
            frozenset(
                {
                    self.infeed_buffer,
                    *self.extra_infeeds,
                    *(cell for belt in self.belts for cell in belt.path),
                    self.claw_base,
                    *(claw.base for claw in self.extra_claws),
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

    def infeed_buffers(self) -> tuple[Cell, ...]:
        """Every package spawn point, primary first."""
        return (self.infeed_buffer, *self.extra_infeeds)

    def pick_cells(self) -> tuple[Cell, ...]:
        """One infeed pickup cell per spawn point, primary first."""
        return (self.infeed_pick, *self.infeed_picks)

    def claw_specs(self) -> tuple[ClawSpec, ...]:
        """Every claw station; the primary claw unloads the last line unless stated."""
        belt = len(self.belts) - 1 if self.claw_belt is None else self.claw_belt
        primary = ClawSpec("claw_0", self.claw_base, belt)
        return (primary, *self.extra_claws)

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

    def claw_line(self, index: int = 0) -> int:
        """Index of the conveyor line a claw unloads."""
        return self.claw_specs()[index].belt_index

    def claw_pick(self, index: int = 0) -> Cell:
        """The cell a claw takes boxes from: the end of its conveyor line."""
        return self.belts[self.claw_line(index)].path[-1]

    def claw_pick_slot(self, index: int = 0) -> int:
        return len(self.belts[self.claw_line(index)].path) - 1

    def processor_for_cell(self, cell: Cell) -> ProcessorSpec | None:
        """The refiner on a cell, if any."""
        for processor in self.processors:
            if processor.cell == cell:
                return processor
        return None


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
    "ClawSpec",
    "LayoutSpec",
    "ProcessorSpec",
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
