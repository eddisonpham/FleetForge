"""Layout serialization and registry (docs/07 section 3, docs/09 section 7).

Parsing validates, so a client document never reaches the world unchecked.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from fleetforge.errors import ScenarioError
from fleetforge.scenario.layout_validation import validate_layout
from fleetforge.scenario.layouts import BeltSpec, Cell, ClawSpec, LayoutSpec, ProcessorSpec


def layout_to_dict(layout: LayoutSpec) -> dict[str, Any]:
    """Serializable form used by the API, the builder and episode folders."""
    claws = layout.claw_specs()
    return {
        "id": layout.id,
        "grid": {"width": layout.width, "height": layout.height},
        "cells": {
            "infeed_buffer": list(layout.infeed_buffer),
            "infeed_pick": list(layout.infeed_pick),
            "infeed_buffers": [list(cell) for cell in layout.infeed_buffers()],
            "infeed_picks": [list(cell) for cell in layout.pick_cells()],
            "belt_load": list(layout.belt_loads[0]),
            "belt_loads": [list(cell) for cell in layout.belt_loads],
            "belt_a": [list(cell) for cell in layout.belts[0].path],
            "belt_b": [list(cell) for cell in layout.belts[-1].path]
            if len(layout.belts) > 1
            else [],
            "claw_base": list(layout.claw_base),
            "claw_bases": [list(claw.base) for claw in claws],
            "staging": list(layout.staging),
            "staging_pick": list(layout.staging_pick),
            "staging_picks": [list(cell) for cell in layout.staging_pick_cells()],
            "shelf_drop": list(layout.shelf_drop),
            "shelf_drops": [list(cell) for cell in layout.shelf_drops()],
            "shelf": [list(cell) for cell in layout.shelf],
            "obstacles": [list(cell) for cell in layout.obstacles],
        },
        "belts": [
            {
                "id": belt.id,
                "path": [list(cell) for cell in belt.path],
                "receives_from": belt.receives_from,
                "merge_from": list(belt.merge_from),
            }
            for belt in layout.belts
        ],
        "claws": [
            {"id": claw.id, "base": list(claw.base), "belt": claw.belt_index} for claw in claws
        ],
        "claw_belt": layout.claw_belt,
        "processors": [
            {
                "id": processor.id,
                "cell": list(processor.cell),
                "belt": processor.belt_index,
                "ticks": processor.ticks,
            }
            for processor in layout.processors
        ],
        "amr_starts": [list(cell) for cell in layout.amr_starts],
        "props": [{"kind": kind, "cell": list(cell)} for kind, cell in layout.props],
        **(
            {"amr_resolution": layout.amr_resolution}
            if layout.amr_resolution != "sequential"
            else {}
        ),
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
            merge_from=tuple(str(name) for name in row.get("merge_from", [])),
        )
        for row in belts_raw
    )
    claws = tuple(
        ClawSpec(
            id=str(row.get("id", f"claw_{index + 1}")),
            base=_cell(row["base"], "layout.claws"),
            belt_index=int(row["belt"]),
        )
        for index, row in enumerate(data.get("claws", []))
        if index > 0
    )
    processors = tuple(
        ProcessorSpec(
            id=str(row.get("id", f"refiner_{index}")),
            cell=_cell(row["cell"], "layout.processors"),
            belt_index=int(row["belt"]),
            ticks=int(row.get("ticks", 8)),
        )
        for index, row in enumerate(data.get("processors", []))
    )
    layout = LayoutSpec(
        id=str(data.get("id", "custom")),
        width=width,
        height=height,
        infeed_buffer=_cell(cells["infeed_buffer"], "layout.infeed_buffer"),
        infeed_pick=_cell(cells["infeed_pick"], "layout.infeed_pick"),
        infeed_picks=tuple(
            _cell(cell, "layout.infeed_picks") for cell in _list_from(cells, "infeed_picks")[1:]
        ),
        belt_loads=_load_cells(cells),
        belts=belts,
        claw_base=_cell(cells["claw_base"], "layout.claw_base"),
        staging=_cell(cells["staging"], "layout.staging"),
        staging_pick=_cell(cells["staging_pick"], "layout.staging_pick"),
        staging_picks=tuple(
            _cell(cell, "layout.staging_picks") for cell in cells.get("staging_picks", [])[1:]
        ),
        shelf_drop=_cell(cells["shelf_drop"], "layout.shelf_drop"),
        extra_shelf_drops=tuple(
            _cell(cell, "layout.shelf_drops") for cell in cells.get("shelf_drops", [])[1:]
        ),
        shelf=_cells(cells["shelf"], "layout.shelf"),
        obstacles=_cells(cells["obstacles"], "layout.obstacles"),
        amr_starts=_cells(starts, "layout.amr_starts"),
        props=tuple(
            (str(row["kind"]), _cell(row["cell"], "layout.props")) for row in data.get("props", [])
        ),
        extra_infeeds=tuple(
            _cell(cell, "layout.cells.infeed_buffers")
            for cell in _list_from(cells, "infeed_buffers")[1:]
        ),
        extra_claws=claws,
        processors=processors,
        claw_belt=_primary_claw_belt(data),
        amr_resolution=str(data.get("amr_resolution", "sequential")),
    )
    validate_layout(layout)
    return layout


def _primary_claw_belt(data: dict[str, Any]) -> int | None:
    """Belt index of claw 0 when the document states it (the builder always does)."""
    rows = data.get("claws", [])
    if rows and "belt" in rows[0]:
        return int(rows[0]["belt"])
    return None


def _list_from(cells: dict[str, Any], name: str) -> list[Any]:
    """Read a list field, falling back to the matching single-cell field."""
    if name in cells:
        return list(cells[name])
    single = {"infeed_buffers": "infeed_buffer", "infeed_picks": "infeed_pick"}[name]
    return [cells[single]] if single in cells else []


def _load_cells(cells: dict[str, Any]) -> tuple[Cell, ...]:
    """Load cells from either the list form or the single-cell builder form."""
    if "belt_loads" in cells:
        return _cells(cells["belt_loads"], "layout.belt_loads")
    return (_cell(cells["belt_load"], "layout.belt_load"),)


def register_layout(layout: LayoutSpec) -> str:
    """Register a layout under a content id and return that id (idempotent).

    A layout read back from an episode folder already carries the id the episode recorded. That
    id must resolve again even when the serializer gained fields since the episode was saved, so
    a stored custom id wins over a freshly computed digest.
    """
    from fleetforge.scenario.layouts import LAYOUTS

    payload = layout_to_dict(layout)
    payload.pop("id", None)
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")
    ).hexdigest()[:10]
    computed = f"custom-{digest}"
    layout_id = layout.id if layout.id.startswith("custom-") else computed
    for candidate in {layout_id, computed}:
        if candidate not in LAYOUTS:
            LAYOUTS[candidate] = replace(layout, id=candidate)
    return layout_id


def register_episode_layout(root: Path) -> None:
    """Register ``layout.json`` from an episode folder so replay can rebuild the world."""
    path = root / "layout.json"
    if not path.is_file():
        return
    register_layout(layout_from_dict(json.loads(path.read_text("utf-8"))))


__all__ = [
    "layout_from_dict",
    "layout_to_dict",
    "register_episode_layout",
    "register_layout",
]
