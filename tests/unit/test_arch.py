"""T-ARCH-1: import layering of docs/03 section 1."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src" / "fleetforge"

ALLOWED: dict[str, set[str]] = {
    "catalogue": set(),
    "scenario": {"catalogue"},
    "rng": set(),
    "world": {"catalogue", "scenario"},
    "dynamics": {"catalogue", "world", "scenario", "rng"},
    "disruptions": {"world", "scenario", "rng", "catalogue"},
    "observation": {"world", "scenario", "rng", "disruptions", "catalogue"},
    "native": {"catalogue", "scenario"},
    "sim": {
        "catalogue",
        "scenario",
        "rng",
        "world",
        "dynamics",
        "disruptions",
        "observation",
        "native",
    },
    "controllers": {"catalogue", "scenario", "observation", "rng"},
    "recording": {"catalogue", "sim", "world", "scenario", "disruptions", "observation"},
    "runner": {"sim", "scenario", "controllers"},
    "replay": {"sim", "recording", "controllers", "runner", "scenario", "disruptions"},
    "envs": {"sim", "observation", "scenario"},
    "server": {"sim", "recording", "replay", "runner", "controllers", "scenario"},
}
ALL_LAYERS = set(ALLOWED) | {"cli"}
# catalogue is a constant-only leaf; the docs/03 table omits it where it is implied (D-010).
ALWAYS_ALLOWED = {"version", "errors", "catalogue"}


def module_imports(path: Path) -> set[str]:
    """Top-level fleetforge subpackages imported by one file."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names = [node.module]
        else:
            continue
        for name in names:
            parts = name.split(".")
            if parts[0] == "fleetforge" and len(parts) > 1:
                found.add(parts[1])
    return found


def layer_of(path: Path) -> str:
    rel = path.relative_to(SRC)
    return rel.parts[0] if len(rel.parts) > 1 else "root"


@pytest.mark.parametrize("path", sorted(SRC.rglob("*.py")), ids=lambda p: p.name)
def test_import_direction(path: Path) -> None:
    layer = layer_of(path)
    if layer in ("root", "cli"):
        return
    allowed = ALLOWED[layer]
    for imported in module_imports(path):
        if imported in ALWAYS_ALLOWED or imported == layer:
            continue
        assert imported in allowed, f"{path.name} (layer {layer}) may not import {imported}"
        assert imported in ALL_LAYERS


def test_controllers_never_import_world_or_dynamics() -> None:
    for path in (SRC / "controllers").rglob("*.py"):
        found = module_imports(path)
        assert "world" not in found, f"{path.name} imports world (invariant P1)"
        assert "dynamics" not in found, f"{path.name} imports dynamics (invariant P1)"


def test_import_scanner_sees_a_known_import() -> None:
    """Sabotage check: the scanner must detect a real import."""
    assert module_imports(SRC / "scenario" / "presets.py") == {"catalogue", "errors", "scenario"}
