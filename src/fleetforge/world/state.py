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
    """The claw station phase machine."""

    phase: int = 0
    timer: int = 0
    held_box: int = -1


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

    def copy(self) -> Overlays:
        return Overlays(
            grasp_fail=self.grasp_fail,
            payload_drop=self.payload_drop,
            amr_unavail=self.amr_unavail,
            demand_mult=self.demand_mult,
            sensor_mask=self.sensor_mask,
        )


@dataclass(slots=True)
class Counters:
    """The eleven counters of docs/04 section 4."""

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


@dataclass(slots=True)
class World:
    """Complete simulation state at one tick.

    ``belts`` holds one entry per conveyor line, in layout order. A layout may declare any number
    of lines; line 0 is the supply line and the last line feeds the claw.
    """

    tick: int = 0
    counters: Counters = field(default_factory=Counters)
    infeed: list[int] = field(default_factory=list)
    belts: list[Belt] = field(default_factory=list)
    claw: Claw = field(default_factory=Claw)
    staging: list[int] = field(default_factory=list)
    assembler: list[int] = field(default_factory=list)
    van: Van = field(default_factory=Van)
    amrs: list[Amr] = field(default_factory=list)
    boxes: list[Box] = field(default_factory=list)
    overlays: Overlays = field(default_factory=Overlays)
    active_events: list[int] = field(default_factory=list)
    layout: LayoutSpec = DEFAULT_LAYOUT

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
        """The line an AMR loads: the first line."""
        return self.belts[0]

    def output_belt(self) -> Belt:
        """The line the claw unloads: the last line."""
        return self.belts[-1]


__all__ = ["Amr", "Belt", "Box", "Claw", "Counters", "Overlays", "Van", "World"]
