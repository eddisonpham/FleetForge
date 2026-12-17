"""Every rule a layout document must satisfy before it reaches the world (docs/04 1 and 2)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fleetforge.catalogue.entities import (
    MAX_AMR_COUNT,
    MAX_CLAW_COUNT,
    MAX_SPAWN_COUNT,
    SPAWN_CAPACITY,
)
from fleetforge.errors import ScenarioError

if TYPE_CHECKING:
    from fleetforge.scenario.layouts import BeltSpec, Cell, LayoutSpec

MAX_BELT_PATH = 5
PROP_KINDS = ("pallet", "bin", "charger", "barrier")
MAX_PROCESSOR_TICKS = 120


def validate_layout(layout: LayoutSpec) -> None:
    """Raise :class:`ScenarioError` for any invalid layout document."""
    if layout.width < 3 or layout.height < 3:
        raise ScenarioError("grid must be at least 3x3", path="layout.grid", rule="grid-size")
    if layout.amr_resolution not in ("sequential", "simultaneous"):
        raise ScenarioError(
            f"unknown amr_resolution {layout.amr_resolution!r}",
            path="layout.amr_resolution",
            rule="amr-resolution",
        )
    if not layout.belts:
        raise ScenarioError("at least one belt is required", path="layout.belts", rule="belts")
    seen: set[Cell] = set()
    for index, belt in enumerate(layout.belts):
        _check_belt(layout, belt, index, seen)
        if belt.id in {other.id for other in layout.belts if other is not belt}:
            raise ScenarioError(
                f"duplicate belt id {belt.id!r}", path="layout.belts", rule="belt-id"
            )
    _check_stations(layout, seen)
    _check_infeeds(layout, seen)
    _check_picks(layout, seen)
    _check_staging_picks(layout, seen)
    _check_loads(layout, seen)
    _check_claws(layout, seen)
    _check_processors(layout)
    _check_props(layout, seen)
    _check_amr_starts(layout)


def _check_belt(layout: LayoutSpec, belt: BeltSpec, index: int, seen: set[Cell]) -> None:
    path = belt.path
    if not 1 <= len(path) <= MAX_BELT_PATH:
        raise ScenarioError(
            f"{belt.id} must have 1..{MAX_BELT_PATH} cells",
            path=f"layout.belts.{belt.id}",
            rule="belt-length",
        )
    for cell in path:
        if not layout.in_grid(*cell):
            raise ScenarioError(
                f"{belt.id} cell {cell} is outside the grid",
                path=f"layout.belts.{belt.id}",
                rule="in-grid",
            )
        if cell in seen:
            raise ScenarioError(
                f"{belt.id} cell {cell} is used twice",
                path=f"layout.belts.{belt.id}",
                rule="overlap",
            )
        seen.add(cell)
    for first, second in zip(path, path[1:], strict=False):
        if abs(first[0] - second[0]) + abs(first[1] - second[1]) != 1:
            raise ScenarioError(
                f"{belt.id} path is not contiguous at {first} -> {second}",
                path=f"layout.belts.{belt.id}",
                rule="contiguous",
            )
    _check_sources(layout, belt, index)


def _check_sources(layout: LayoutSpec, belt: BeltSpec, index: int) -> None:
    """Every source line must come earlier and end next to this line's first cell."""
    sources = belt.sources()
    if index == 0 and sources:
        raise ScenarioError(
            "the first belt cannot receive from another belt",
            path=f"layout.belts.{belt.id}",
            rule="handoff",
        )
    if index > 0 and not sources:
        # A parallel lane is a root: it has its own load cell and no upstream line.
        return
    # A plain chain keeps its legacy rule: the previous line feeds this one.
    if not belt.merge_from and index > 0 and sources[0] != layout.belts[index - 1].id:
        raise ScenarioError(
            f"{belt.id} must receive from {layout.belts[index - 1].id!r}",
            path=f"layout.belts.{belt.id}",
            rule="handoff",
        )
    ids = {other.id: position for position, other in enumerate(layout.belts)}
    for source in sources:
        if source not in ids:
            raise ScenarioError(
                f"{belt.id} receives from unknown line {source!r}",
                path=f"layout.belts.{belt.id}",
                rule="handoff",
            )
        if ids[source] >= index:
            raise ScenarioError(
                f"{belt.id} must receive from an earlier line than itself",
                path=f"layout.belts.{belt.id}",
                rule="handoff",
            )
        if belt.path[0] not in _neighbours(layout.belts[ids[source]].path[-1]):
            raise ScenarioError(
                f"{belt.id} must start next to the end of {source}",
                path=f"layout.belts.{belt.id}",
                rule="handoff",
            )


def _neighbours(cell: Cell) -> set[Cell]:
    x, y = cell
    return {(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)}


def _check_stations(layout: LayoutSpec, seen: set[Cell]) -> None:
    stations = {
        "infeed_buffer": layout.infeed_buffer,
        "infeed_pick": layout.infeed_pick,
        "claw_base": layout.claw_base,
        "staging": layout.staging,
        "staging_pick": layout.staging_pick,
        "shelf_drop": layout.shelf_drop,
    }
    for name, cell in stations.items():
        if not layout.in_grid(*cell):
            raise ScenarioError(
                f"{name} cell {cell} is outside the grid", path=f"layout.{name}", rule="in-grid"
            )
        if cell in seen:
            raise ScenarioError(
                f"{name} cell {cell} overlaps a belt", path=f"layout.{name}", rule="overlap"
            )
        seen.add(cell)
    for cell in layout.extra_shelf_drops:
        if not layout.in_grid(*cell):
            raise ScenarioError(
                f"offload pad {cell} is outside the grid", path="layout.shelf_drops", rule="in-grid"
            )
        if cell in seen:
            raise ScenarioError(
                f"offload pad {cell} overlaps another element",
                path="layout.shelf_drops",
                rule="overlap",
            )
        seen.add(cell)
    for name in ("shelf", "obstacles"):
        for cell in getattr(layout, name):
            if not layout.in_grid(*cell):
                raise ScenarioError(
                    f"{name} cell {cell} is outside the grid", path=f"layout.{name}", rule="in-grid"
                )
            if cell in seen:
                raise ScenarioError(
                    f"{name} cell {cell} overlaps another element",
                    path=f"layout.{name}",
                    rule="overlap",
                )
            seen.add(cell)
    if not 1 <= len(layout.belt_loads) <= len(layout.belts):
        raise ScenarioError(
            f"1..{len(layout.belts)} load cells are required, one per loaded line",
            path="layout.belt_loads",
            rule="load-count",
        )
    if len(layout.pick_cells()) < 1:
        raise ScenarioError(
            "at least one supply pickup cell is required",
            path="layout.infeed_picks",
            rule="pick-count",
        )


def _check_infeeds(layout: LayoutSpec, seen: set[Cell]) -> None:
    """Spawn points are distinct blocked cells, each with its own pickup cell."""
    buffers = layout.infeed_buffers()
    if not 1 <= len(buffers) <= MAX_SPAWN_COUNT:
        raise ScenarioError(
            f"1..{MAX_SPAWN_COUNT} spawn points are allowed",
            path="layout.extra_infeeds",
            rule="spawn-count",
        )
    if len(set(buffers)) != len(buffers):
        raise ScenarioError(
            "spawn points must be distinct cells", path="layout.extra_infeeds", rule="overlap"
        )
    for cell in layout.extra_infeeds:
        if not layout.in_grid(*cell):
            raise ScenarioError(
                f"spawn point {cell} is outside the grid",
                path="layout.extra_infeeds",
                rule="in-grid",
            )
        if cell in seen:
            raise ScenarioError(
                f"spawn point {cell} overlaps another element",
                path="layout.extra_infeeds",
                rule="overlap",
            )
        seen.add(cell)
    if len(layout.pick_cells()) != len(buffers):
        raise ScenarioError(
            "every spawn point needs one infeed pickup cell",
            path="layout.infeed_picks",
            rule="pick-count",
        )


def _check_picks(layout: LayoutSpec, seen: set[Cell]) -> None:
    """Each pickup cell must touch its own spawn point and be distinct."""
    for index, cell in enumerate(layout.pick_cells()):
        buffer = layout.infeed_buffers()[index]
        if not layout.in_grid(*cell):
            raise ScenarioError(
                f"infeed pickup {cell} is outside the grid",
                path="layout.infeed_picks",
                rule="in-grid",
            )
        if index > 0 and cell in seen:
            raise ScenarioError(
                f"infeed pickup {cell} overlaps another element",
                path="layout.infeed_picks",
                rule="overlap",
            )
        if cell not in _neighbours(buffer):
            raise ScenarioError(
                f"infeed pickup {cell} must be next to spawn point {index}",
                path="layout.infeed_picks",
                rule="pick-cell",
            )
        seen.add(cell)


def _check_staging_picks(layout: LayoutSpec, seen: set[Cell]) -> None:
    """Extra staging pickup cells must touch the staging cell and be distinct."""
    staging = layout.staging
    for cell in layout.staging_picks:
        if not layout.in_grid(*cell):
            raise ScenarioError(
                f"staging pickup {cell} is outside the grid",
                path="layout.staging_picks",
                rule="in-grid",
            )
        if cell in seen:
            raise ScenarioError(
                f"staging pickup {cell} overlaps another element",
                path="layout.staging_picks",
                rule="overlap",
            )
        if cell not in _neighbours(staging):
            raise ScenarioError(
                f"staging pickup {cell} must be next to the staging cell",
                path="layout.staging_picks",
                rule="staging-pick-cell",
            )
        seen.add(cell)


def _check_loads(layout: LayoutSpec, seen: set[Cell]) -> None:
    """Every load cell must sit next to the entry of the line it loads."""
    for index, cell in enumerate(layout.belt_loads):
        if not layout.in_grid(*cell):
            raise ScenarioError(
                f"load cell {cell} is outside the grid", path="layout.belt_loads", rule="in-grid"
            )
        if cell in seen:
            raise ScenarioError(
                f"load cell {cell} overlaps another element",
                path="layout.belt_loads",
                rule="overlap",
            )
        if cell not in _neighbours(layout.belts[index].path[0]):
            raise ScenarioError(
                f"load cell {cell} must be next to the entry of {layout.belts[index].id}",
                path="layout.belt_loads",
                rule="load-cell",
            )
        seen.add(cell)


def _check_claws(layout: LayoutSpec, seen: set[Cell]) -> None:
    """Every claw unloads its own line and its base is a free cell."""
    claws = layout.claw_specs()
    if not 1 <= len(claws) <= MAX_CLAW_COUNT:
        raise ScenarioError(
            f"1..{MAX_CLAW_COUNT} claw stations are allowed",
            path="layout.extra_claws",
            rule="claw-count",
        )
    used_belts: set[int] = set()
    for index, claw in enumerate(claws):
        if index > 0:
            if not layout.in_grid(*claw.base):
                raise ScenarioError(
                    f"claw {index} base is outside the grid",
                    path="layout.extra_claws",
                    rule="in-grid",
                )
            if claw.base in seen:
                raise ScenarioError(
                    f"claw {index} base {claw.base} overlaps another element",
                    path="layout.extra_claws",
                    rule="overlap",
                )
            seen.add(claw.base)
        if not 0 <= claw.belt_index < len(layout.belts):
            raise ScenarioError(
                f"claw {index} names an unknown conveyor line",
                path="layout.extra_claws",
                rule="claw-belt",
            )
        if claw.belt_index in used_belts:
            raise ScenarioError(
                "two claws cannot unload the same conveyor line",
                path="layout.extra_claws",
                rule="claw-belt",
            )
        used_belts.add(claw.belt_index)


def _check_processors(layout: LayoutSpec) -> None:
    """Every refiner sits on a line cell, has a positive cycle and a unique id."""
    ids = [processor.id for processor in layout.processors]
    if len(set(ids)) != len(ids):
        raise ScenarioError(
            "refiner ids must be distinct", path="layout.processors", rule="processor-id"
        )
    for processor in layout.processors:
        if not 0 <= processor.belt_index < len(layout.belts):
            raise ScenarioError(
                f"refiner {processor.id} names an unknown conveyor line",
                path="layout.processors",
                rule="processor-belt",
            )
        if processor.cell not in layout.belts[processor.belt_index].path:
            raise ScenarioError(
                f"refiner {processor.id} must sit on its conveyor line",
                path="layout.processors",
                rule="processor-cell",
            )
        if not 1 <= processor.ticks <= MAX_PROCESSOR_TICKS:
            raise ScenarioError(
                f"refiner {processor.id} cycles in 1..{MAX_PROCESSOR_TICKS} ticks",
                path="layout.processors",
                rule="processor-ticks",
            )
    if len(layout.processors) * SPAWN_CAPACITY > 24:
        raise ScenarioError(
            "too many refiners for one floor", path="layout.processors", rule="processor-count"
        )


def _check_props(layout: LayoutSpec, seen: set[Cell]) -> None:
    for kind, cell in layout.props:
        if kind not in PROP_KINDS:
            raise ScenarioError(
                f"unknown prop {kind!r} (known: {', '.join(PROP_KINDS)})",
                path="layout.props",
                rule="prop-kind",
            )
        if not layout.in_grid(*cell):
            raise ScenarioError(
                f"{kind} cell {cell} is outside the grid", path="layout.props", rule="in-grid"
            )
        if cell in seen:
            raise ScenarioError(
                f"{kind} cell {cell} overlaps another element",
                path="layout.props",
                rule="overlap",
            )
        seen.add(cell)


def _check_amr_starts(layout: LayoutSpec) -> None:
    if not 2 <= len(layout.amr_starts) <= MAX_AMR_COUNT:
        raise ScenarioError(
            f"2..{MAX_AMR_COUNT} AMR start cells are required", path="layout.amr_starts"
        )
    if len(set(layout.amr_starts)) != len(layout.amr_starts):
        raise ScenarioError("AMR start cells must be distinct", path="layout.amr_starts")
    for cell in layout.amr_starts:
        if not layout.standable(*cell):
            raise ScenarioError(
                f"AMR start {cell} is not standable", path="layout.amr_starts", rule="standable"
            )


__all__ = ["MAX_BELT_PATH", "PROP_KINDS", "validate_layout"]
