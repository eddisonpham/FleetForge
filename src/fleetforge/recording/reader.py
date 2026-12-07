"""Reading episode folders (docs/07 section 5)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from fleetforge.errors import EpisodeError
from fleetforge.recording.schema import TABLES
from fleetforge.scenario.layouts import LayoutSpec, layout_from_dict, register_layout
from fleetforge.version import SCHEMA_VERSION


@dataclass(slots=True)
class Episode:
    """Everything an episode folder holds."""

    path: Path
    manifest: dict[str, Any]
    scenario: dict[str, Any]
    summary: dict[str, Any]
    tables: dict[str, pa.Table] = field(default_factory=dict)
    validation: dict[str, Any] | None = None
    layout: LayoutSpec | None = None

    def rows(self, name: str) -> list[dict[str, Any]]:
        return [dict(row) for row in self.tables[name].to_pylist()]

    @property
    def trajectory(self) -> list[dict[str, Any]]:
        return self.rows("trajectory.parquet")

    @property
    def agent_steps(self) -> list[dict[str, Any]]:
        return self.rows("agent_steps.parquet")

    @property
    def events(self) -> list[dict[str, Any]]:
        return self.rows("events.parquet")

    @property
    def boxes(self) -> list[dict[str, Any]]:
        return self.rows("boxes.parquet")


def read_episode(path: Path | str) -> Episode:
    """Load an episode folder, refusing unknown major schema versions."""
    root = Path(path)
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise EpisodeError(f"no manifest.json in {root}")
    manifest = json.loads(manifest_path.read_text("utf-8"))
    major = int(manifest.get("schema_version", 0))
    if major != SCHEMA_VERSION:
        raise EpisodeError(f"unsupported schema_version {major}; this build reads {SCHEMA_VERSION}")
    summary = _read_json(root / "summary.json")
    scenario = _read_yaml(root / "scenario.yaml")
    layout = None
    layout_path = root / "layout.json"
    if layout_path.is_file():
        layout = layout_from_dict(_read_json(layout_path))
        register_layout(layout)
    tables: dict[str, pa.Table] = {}
    for name in TABLES:
        file = root / name
        tables[name] = pq.read_table(file) if file.is_file() else pa.table({})
    validation = (
        _read_json(root / "validation.json") if (root / "validation.json").is_file() else None
    )
    return Episode(
        path=root,
        manifest=manifest,
        scenario=scenario,
        summary=summary,
        tables=tables,
        validation=validation,
        layout=layout,
    )


def _read_json(path: Path) -> dict[str, Any]:
    return dict(json.loads(path.read_text("utf-8")))


def _read_yaml(path: Path) -> dict[str, Any]:
    import yaml

    return dict(yaml.safe_load(path.read_text("utf-8")))


__all__ = ["Episode", "read_episode"]
