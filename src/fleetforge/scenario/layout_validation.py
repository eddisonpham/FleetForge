"""Layout validation (docs/04 sections 1 and 2).

Kept apart from the layout model so the model file stays readable: this module holds every rule
that a layout document must satisfy before it reaches the world.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fleetforge.catalogue.entities import MAX_AMR_COUNT
from fleetforge.errors import ScenarioError

if TYPE_CHECKING:
    from fleetforge.scenario.layouts import BeltSpec, Cell, LayoutSpec

MAX_BELT_PATH = 5
PROP_KINDS = ("pallet", "bin", "charger", "barrier")


def validate_layout(layout: LayoutSpec) -> None:
    """Raise :class:`ScenarioError` for any invalid layout document."""
    if layout.width < 3 or layout.height < 3:
        raise ScenarioError("grid must be at least 3x3", path="layout.grid", rule="grid-size")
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
    _check_picks(layout, seen)
    _check_staging_picks(layout, seen)
    _check_loads(layout, seen)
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
    if index == 0 and belt.receives_from is not None:
        raise ScenarioError(
            "the first belt cannot receive from another belt",
            path=f"layout.belts.{belt.id}",
            rule="handoff",
        )
    if index > 0:
        previous = layout.belts[index - 1]
        if belt.receives_from != previous.id:
            raise ScenarioError(
                f"{belt.id} must receive from {previous.id!r}",
                path=f"layout.belts.{belt.id}",
                rule="handoff",
            )
        if belt.path[0] not in _neighbours(previous.path[-1]):
            raise ScenarioError(
                f"{belt.id} must start next to the end of {previous.id}",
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
    if len(layout.pick_cells()) != len(layout.belt_loads):
        raise ScenarioError(
            "every supply lane needs one infeed pickup cell",
            path="layout.infeed_picks",
            rule="pick-count",
        )


def _check_picks(layout: LayoutSpec, seen: set[Cell]) -> None:
    """Extra pickup cells must touch the infeed buffer and be distinct."""
    buffer = layout.infeed_buffer
    for cell in layout.infeed_picks:
        if not layout.in_grid(*cell):
            raise ScenarioError(
                f"infeed pickup {cell} is outside the grid",
                path="layout.infeed_picks",
                rule="in-grid",
            )
        if cell in seen:
            raise ScenarioError(
                f"infeed pickup {cell} overlaps another element",
                path="layout.infeed_picks",
                rule="overlap",
            )
        if cell not in _neighbours(buffer):
            raise ScenarioError(
                f"infeed pickup {cell} must be next to the infeed buffer",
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
