"""Plain-data world state (docs/04 section 4). Integers only; rules live in ``dynamics``."""

from __future__ import annotations

from dataclasses import dataclass, field

from fleetforge.catalogue.entities import (
    BELT_NOMINAL_SPEED,
    BELT_SLOTS,
    COUNTER_NAMES,
    NEUTRAL_AMR_UNAVAIL,
    NEUTRAL_DEMAND_MULT,
    NEUTRAL_GRASP_FAIL,
    NEUTRAL_PAYLOAD_DROP,
    NEUTRAL_SENSOR_MASK,
)
from fleetforge.catalogue.materials import MATERIAL_NAMES, PRODUCTS
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, LayoutSpec


@dataclass(slots=True)
class Box:
    """One admitted box (docs/04 section 4)."""

    id: int
    status: int
    material: int = 0
    processed: int = 0
    arrival_tick: int = 0
    delivered_tick: int = -1
    shipped_tick: int = -1


@dataclass(slots=True)
class Belt:
    """One conveyor line: one state per layout cell, a permille accumulator and a speed."""

    slots: list[int] = field(default_factory=lambda: [-1] * BELT_SLOTS)
    progress: int = 0
    speed: int = BELT_NOMINAL_SPEED


@dataclass(slots=True)
class Claw:
    """One claw station phase machine."""

    phase: int = 0
    timer: int = 0
    held_box: int = -1


@dataclass(slots=True)
class Processor:
    """One refining machine: a box inside it, a countdown and a broken flag."""

    id: str
    belt: int
    cell: tuple[int, int]
    ticks: int
    box: int = -1
    timer: int = 0
    broken: bool = False

    def state_code(self) -> int:
        """0 idle, 1 refining, 2 broken, 3 done but the output cell is full."""
        if self.broken:
            return 2
        if self.box < 0:
            return 0
        return 1 if self.timer > 0 else 3


@dataclass(slots=True)
class Amr:
    """One AMR: cell and carried box."""

    x: int
    y: int
    carrying: int = -1


@dataclass(slots=True)
class Overlays:
    """Event-derived overlay values (docs/06 section 2). Neutral by default."""

    grasp_fail: int = NEUTRAL_GRASP_FAIL
    payload_drop: int = NEUTRAL_PAYLOAD_DROP
    amr_unavail: int = NEUTRAL_AMR_UNAVAIL
    demand_mult: int = NEUTRAL_DEMAND_MULT
    sensor_mask: int = NEUTRAL_SENSOR_MASK
    machine_mask: int = 0

    def copy(self) -> Overlays:
        return Overlays(
            grasp_fail=self.grasp_fail,
            payload_drop=self.payload_drop,
            amr_unavail=self.amr_unavail,
            demand_mult=self.demand_mult,
            sensor_mask=self.sensor_mask,
            machine_mask=self.machine_mask,
        )


@dataclass(slots=True)
class Counters:
    """The thirteen counters of docs/04 section 4."""

    arrivals: int = 0
    admitted: int = 0
    rejected: int = 0
    delivered: int = 0
    dropped: int = 0
    grasp_failures: int = 0
    blocked_moves: int = 0
    invalid_actions: int = 0
    exit_supply: int = 0
    exit_transport: int = 0
    exit_transfer: int = 0
    combined: int = 0
    shipped: int = 0

    def as_dict(self) -> dict[str, int]:
        return {name: int(getattr(self, name)) for name in COUNTER_NAMES}

    def bump(self, name: str, amount: int = 1) -> None:
        setattr(self, name, int(getattr(self, name)) + amount)


@dataclass(slots=True)
class Van:
    """The delivery van: parked away (timer to the next visit) or docked and loading."""

    phase: int = 0
    timer: int = 50
    load: int = 0


def _default_infeeds() -> list[list[int]]:
    return [[]]


def _default_claws() -> list[Claw]:
    return [Claw()]


@dataclass(slots=True)
class World:
    """Complete simulation state at one tick.

    ``belts`` holds one entry per conveyor line, in layout order. ``infeed_buffers`` holds one
    list per package spawn point. ``claws`` holds one phase machine per claw station.
    """

    tick: int = 0
    counters: Counters = field(default_factory=Counters)
    belts: list[Belt] = field(default_factory=list)
    staging: list[int] = field(default_factory=list)
    assembler: list[int] = field(default_factory=list)
    van: Van = field(default_factory=Van)
    amrs: list[Amr] = field(default_factory=list)
    boxes: list[Box] = field(default_factory=list)
    overlays: Overlays = field(default_factory=Overlays)
    active_events: list[int] = field(default_factory=list)
    layout: LayoutSpec = DEFAULT_LAYOUT
    infeed_buffers: list[list[int]] = field(default_factory=_default_infeeds)
    claws: list[Claw] = field(default_factory=_default_claws)
    processors: list[Processor] = field(default_factory=list)

    @property
    def infeed(self) -> list[int]:
        """The first spawn point's queue (the single queue of a one-spawn floor)."""
        return self.infeed_buffers[0]

    @infeed.setter
    def infeed(self, value: list[int]) -> None:
        """Replace the first spawn point's queue (legacy single-queue callers)."""
        if self.infeed_buffers:
            self.infeed_buffers[0] = list(value)
        else:
            self.infeed_buffers = [list(value)]

    @property
    def claw(self) -> Claw:
        """The first claw station (the only claw of a single-claw floor)."""
        return self.claws[0]

    def box(self, box_id: int) -> Box:
        """Box record by id (ids are dense and assigned in admission order)."""
        return self.boxes[box_id]

    def add_box(self, status: int, arrival_tick: int, processed: int = 0, material: int = 0) -> Box:
        """Append a box with the next id and count the admission."""
        box = Box(
            id=len(self.boxes),
            status=status,
            material=material,
            processed=processed,
            arrival_tick=arrival_tick,
        )
        self.boxes.append(box)
        return box

    def in_system(self) -> int:
        """Boxes still inside the building (not dropped, shipped or consumed by the assembler)."""
        return sum(1 for box in self.boxes if box.status not in (6, 8, 9))

    def shelf_stock(self) -> int:
        """Delivered boxes the van has not taken yet."""
        return sum(1 for box in self.boxes if box.status == 5)

    def product_counts(self) -> dict[str, int]:
        """Products made so far, one count per recipe (docs/04 section 9.1)."""
        counts = {MATERIAL_NAMES[material]: 0 for material in PRODUCTS}
        for box in self.boxes:
            if box.material in PRODUCTS:
                counts[MATERIAL_NAMES[box.material]] += 1
        return counts

    def belt_counts(self) -> list[int]:
        """Occupied slot counts, one per conveyor line in layout order."""
        return [sum(1 for value in belt.slots if value >= 0) for belt in self.belts]

    def belt(self, index: int) -> Belt:
        """The conveyor line at ``index``."""
        return self.belts[index]

    def supply_belt(self) -> Belt:
        """The line an AMR loads first: the first line."""
        return self.belts[0]

    def output_belt(self, index: int = 0) -> Belt:
        """The line claw ``index`` unloads."""
        return self.belts[self.layout.claw_line(index)]

    def infeed_count(self) -> int:
        """Boxes waiting at every spawn point."""
        return sum(len(buffer) for buffer in self.infeed_buffers)

    def infeed_total(self) -> int:
        """Boxes waiting at every spawn point (alias used by summaries)."""
        return self.infeed_count()

    def spawn_index(self, cell: tuple[int, int]) -> int:
        """Index of the spawn point a pickup cell belongs to, or -1."""
        picks = self.layout.pick_cells()
        for index, pick in enumerate(picks):
            if pick == cell:
                return index
        return -1

    def claw_at(self, index: int) -> Claw:
        """The claw station phase machine at ``index``."""
        return self.claws[index]


__all__ = [
    "Amr",
    "Belt",
    "Box",
    "Claw",
    "Counters",
    "Overlays",
    "Processor",
    "Van",
    "World",
]
