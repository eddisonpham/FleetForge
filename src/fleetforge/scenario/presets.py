"""Scenario loading, preset library and override merging (docs/09 section 2 and 6)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from fleetforge.catalogue.entities import EVENT_TYPE_NAMES
from fleetforge.errors import ScenarioError
from fleetforge.scenario.models import Scenario
from fleetforge.scenario.validation import validate_cross_fields

NON_OVERRIDABLE = frozenset({"schema_version", "name", "description", "tier", "layout"})
OVERRIDABLE = frozenset(
    {"horizon", "arrival_permille", "observation_level", "seeds", "disruptions", "controllers"}
)

_REPO_PRESETS = Path(__file__).resolve().parents[3] / "scenarios"
_PACKAGED_PRESETS = Path(__file__).resolve().parents[1] / "scenarios_data"


def preset_directories() -> list[Path]:
    """Directories searched for preset files, repository first."""
    return [dir_ for dir_ in (_REPO_PRESETS, _PACKAGED_PRESETS) if dir_.is_dir()]


def preset_paths() -> dict[str, Path]:
    """Map preset name to file path, repository copy winning."""
    found: dict[str, Path] = {}
    for directory in reversed(preset_directories()):
        for path in sorted(directory.glob("*.yaml")):
            found[path.stem] = path
    return found


def list_presets() -> list[dict[str, str]]:
    """Return preset names, tiers and descriptions, sorted by name."""
    rows = []
    for name, path in sorted(preset_paths().items()):
        raw = _read_file(path)
        rows.append(
            {
                "name": name,
                "tier": str(raw.get("tier", "")),
                "description": str(raw.get("description", "")),
            }
        )
    return rows


def _read_file(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScenarioError(f"cannot read scenario file: {exc}", path=str(path)) from exc
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ScenarioError(f"invalid YAML: {exc}", path=str(path)) from exc
    if not isinstance(data, dict):
        raise ScenarioError("scenario file must contain a mapping", path=str(path))
    return data


def _deep_merge(base: dict[str, Any], overrides: dict[str, Any], prefix: str) -> dict[str, Any]:
    merged = dict(base)
    for key, value in overrides.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value, path)
        else:
            merged[key] = value
    return merged


def apply_overrides(raw: dict[str, Any], overrides: dict[str, Any] | None) -> dict[str, Any]:
    """Merge overrides into a raw scenario, rejecting non-overridable fields."""
    if not overrides:
        return raw
    for key in overrides:
        if key in NON_OVERRIDABLE:
            raise ScenarioError("this field is not overridable", path=key, rule="non-overridable")
        if key not in OVERRIDABLE:
            raise ScenarioError("unknown override field", path=key, rule="overridable-fields")
    return _deep_merge(raw, overrides, "")


def build_scenario(raw: dict[str, Any], source: str = "") -> Scenario:
    """Validate a raw mapping into a resolved scenario."""
    try:
        scenario = Scenario.model_validate(raw)
    except ValidationError as exc:
        error = exc.errors()[0]
        path = ".".join(str(part) for part in error["loc"])
        message = str(error["msg"]).removeprefix("Value error, ")
        raise ScenarioError(message, path=path) from exc
    validate_cross_fields(scenario)
    return scenario


def load_scenario(name_or_path: str, overrides: dict[str, Any] | None = None) -> Scenario:
    """Load a preset by name or a YAML/JSON file, apply overrides, validate and resolve."""
    path = Path(name_or_path)
    if path.suffix in {".yaml", ".yml", ".json"}:
        if not path.is_file():
            raise ScenarioError(f"no such scenario file: {name_or_path}")
        raw = _read_file(path)
    else:
        presets = preset_paths()
        if name_or_path in presets:
            raw = _read_file(presets[name_or_path])
        elif path.is_file():
            raw = _read_file(path)
        else:
            known = ", ".join(sorted(presets)) or "none"
            raise ScenarioError(f"unknown preset {name_or_path!r} (known: {known})")
    return build_scenario(apply_overrides(raw, overrides), source=name_or_path)


def scenario_to_yaml(scenario: Scenario) -> str:
    """Serialize a resolved scenario as YAML for the episode folder."""
    return str(
        yaml.safe_dump(
            scenario.model_dump(mode="json", exclude_none=False),
            sort_keys=False,
            allow_unicode=False,
        )
    )


def scenario_to_json(scenario: Scenario) -> str:
    """Serialize a resolved scenario as JSON (server payloads)."""
    return json.dumps(scenario.model_dump(mode="json"), sort_keys=True)


def normalise_rates(raw: dict[str, int]) -> dict[str, int]:
    """Every event type present, defaulting to zero."""
    return {name: int(raw.get(name, 0)) for name in EVENT_TYPE_NAMES}


__all__ = [
    "NON_OVERRIDABLE",
    "OVERRIDABLE",
    "apply_overrides",
    "build_scenario",
    "list_presets",
    "load_scenario",
    "normalise_rates",
    "preset_paths",
    "scenario_to_json",
    "scenario_to_yaml",
]
