"""Data-driven floor layouts (docs/04 sections 1 and 2).

A layout describes where the stations, conveyor paths, obstacles and agent starts are. The
simulation rules never read coordinates from the catalogue: they read the layout carried by the
world, so a second layout can reuse the same dynamics unchanged.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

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
    MAX_AMR_COUNT,
    OBSTACLES,
    SHELF_CELLS,
    SHELF_DROP,
    STAGING_CELL,
    STAGING_PICK,
)
from fleetforge.errors import ScenarioError

Cell = tuple[int, int]
MAX_BELT_PATH = 5
PROP_KINDS = ("pallet", "bin", "charger", "barrier")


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
        """Cells an AMR may never enter (precomputed in ``__post_init__``)."""
        return self._blocked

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


def layout_to_dict(layout: LayoutSpec) -> dict[str, Any]:
    """Serializable form used by the API, the builder and episode folders."""
    return {
        "id": layout.id,
        "grid": {"width": layout.width, "height": layout.height},
        "cells": {
            "infeed_buffer": list(layout.infeed_buffer),
            "infeed_pick": list(layout.infeed_pick),
            "infeed_picks": [list(cell) for cell in layout.pick_cells()],
            "belt_load": list(layout.belt_loads[0]),
            "belt_loads": [list(cell) for cell in layout.belt_loads],
            "belt_a": [list(cell) for cell in layout.belts[0].path],
            "belt_b": [list(cell) for cell in layout.belts[-1].path]
            if len(layout.belts) > 1
            else [],
            "claw_base": list(layout.claw_base),
            "staging": list(layout.staging),
            "staging_pick": list(layout.staging_pick),
            "shelf_drop": list(layout.shelf_drop),
            "shelf": [list(cell) for cell in layout.shelf],
            "obstacles": [list(cell) for cell in layout.obstacles],
        },
        "belts": [
            {
                "id": belt.id,
                "path": [list(cell) for cell in belt.path],
                "receives_from": belt.receives_from,
            }
            for belt in layout.belts
        ],
        "amr_starts": [list(cell) for cell in layout.amr_starts],
        "props": [{"kind": kind, "cell": list(cell)} for kind, cell in layout.props],
    }


def _cell(value: Any, path: str) -> Cell:
    if not (isinstance(value, (list, tuple)) and len(value) == 2):
        raise ScenarioError("cell must be [x, y]", path=path, rule="cell")
    x, y = value
    if not isinstance(x, int) or not isinstance(y, int):
        raise ScenarioError("cell coordinates must be integers", path=path, rule="cell")
    return (x, y)


def _cells(value: Any, path: str) -> tuple[Cell, ...]:
    if not isinstance(value, (list, tuple)):
        raise ScenarioError("expected a list of cells", path=path, rule="cells")
    return tuple(_cell(row, path) for row in value)


def layout_from_dict(data: dict[str, Any]) -> LayoutSpec:
    """Parse a client layout document (the builder sends exactly this shape)."""
    try:
        grid = data["grid"]
        cells = data["cells"]
        belts_raw = data["belts"]
        starts = data["amr_starts"]
        width = int(grid["width"])
        height = int(grid["height"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ScenarioError(f"malformed layout document: {exc}", path="layout") from exc
    belts = tuple(
        BeltSpec(
            id=str(row["id"]),
            path=_cells(row["path"], f"layout.belts.{row.get('id', '?')}"),
            receives_from=row.get("receives_from"),
        )
        for row in belts_raw
    )
    layout = LayoutSpec(
        id=str(data.get("id", "custom")),
        width=width,
        height=height,
        infeed_buffer=_cell(cells["infeed_buffer"], "layout.infeed_buffer"),
        infeed_pick=_cell(cells["infeed_pick"], "layout.infeed_pick"),
        infeed_picks=tuple(
            _cell(cell, "layout.infeed_picks") for cell in cells.get("infeed_picks", [])[1:]
        ),
        belt_loads=_load_cells(cells),
        belts=belts,
        claw_base=_cell(cells["claw_base"], "layout.claw_base"),
        staging=_cell(cells["staging"], "layout.staging"),
        staging_pick=_cell(cells["staging_pick"], "layout.staging_pick"),
        shelf_drop=_cell(cells["shelf_drop"], "layout.shelf_drop"),
        shelf=_cells(cells["shelf"], "layout.shelf"),
        obstacles=_cells(cells["obstacles"], "layout.obstacles"),
        amr_starts=_cells(starts, "layout.amr_starts"),
        props=tuple(
            (str(row["kind"]), _cell(row["cell"], "layout.props")) for row in data.get("props", [])
        ),
    )
    validate_layout(layout)
    return layout


def _load_cells(cells: dict[str, Any]) -> tuple[Cell, ...]:
    """Load cells from either the list form or the single-cell builder form."""
    if "belt_loads" in cells:
        return _cells(cells["belt_loads"], "layout.belt_loads")
    return (_cell(cells["belt_load"], "layout.belt_load"),)


def register_layout(layout: LayoutSpec) -> str:
    """Register a layout under a content id and return that id (idempotent)."""
    payload = layout_to_dict(layout)
    payload.pop("id", None)
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")
    ).hexdigest()[:10]
    layout_id = f"custom-{digest}"
    if layout_id not in LAYOUTS:
        LAYOUTS[layout_id] = replace(layout, id=layout_id)
    return layout_id


def register_episode_layout(root: Path) -> None:
    """Register ``layout.json`` from an episode folder so replay can rebuild the world."""
    path = root / "layout.json"
    if not path.is_file():
        return
    register_layout(layout_from_dict(json.loads(path.read_text("utf-8"))))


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


from fleetforge.scenario.plants import PLANT_LAYOUTS  # noqa: E402

LAYOUTS.update(PLANT_LAYOUTS)
