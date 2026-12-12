"""Native bridge: availability, version handshake and backend selection (docs/15 section 10).

The Python reference path always works. The compiled module is optional and is loaded
from an ordinary import first, then from the local build folder, so a developer build
never leaves artefacts inside the source tree.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

from fleetforge.errors import BackendError, BackendUnavailable
from fleetforge.version import (
    ABI_VERSION,
    CATALOGUE_VERSION,
    NATIVE_MODULE,
    SCHEMA_VERSION,
    SIMULATOR_VERSION,
)

BACKENDS = ("auto", "py", "native")
ENV_VAR = "FLEETFORGE_BACKEND"
# Steps 17 to 20 port the rules. Until they pass, `auto` resolves to `py` (invariant N4).
ENGINE_READY = False
# Build folders searched when the module is not installed (docs/15 section 11).
BUILD_DIRS = ("native/build", "native/build/Release", "build")
MODULE_SUFFIXES = (".pyd", ".so", ".dylib")

REQUIRED_VERSIONS: dict[str, str] = {
    "simulator": SIMULATOR_VERSION,
    "catalogue": CATALOGUE_VERSION,
    "schema": str(SCHEMA_VERSION),
    "abi": ABI_VERSION,
}


def handshake(reported: dict[str, Any] | None) -> str:
    """Empty string when the module reports the package versions, else the reason."""
    if reported is None:
        return "module reported no versions"
    missing = [key for key in REQUIRED_VERSIONS if key not in reported]
    if missing:
        return f"version keys missing: {', '.join(missing)}"
    wrong = [
        f"{key}={reported[key]!r} (package {value!r})"
        for key, value in REQUIRED_VERSIONS.items()
        if str(reported[key]) != value
    ]
    if wrong:
        return "version mismatch: " + ", ".join(wrong)
    return ""


def _build_candidates() -> list[Path]:
    root = Path(__file__).resolve().parents[3]
    found: list[Path] = []
    for name in BUILD_DIRS:
        folder = root / name
        if not folder.is_dir():
            continue
        found.extend(
            sorted(
                (path for path in folder.iterdir() if path.name.startswith("_native")),
                key=lambda path: path.name,
            )
        )
    return [path for path in found if path.suffix in MODULE_SUFFIXES]


def _import_from_build() -> ModuleType | None:
    for path in _build_candidates():
        spec = importlib.util.spec_from_file_location(NATIVE_MODULE, path)
        if spec is None or spec.loader is None:
            continue
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
        except Exception:  # noqa: BLE001 - a broken build is simply unavailable
            continue
        sys.modules.setdefault(NATIVE_MODULE, module)
        return module
    return None


def _load() -> tuple[ModuleType | None, str]:
    module: ModuleType | None
    try:
        module = importlib.import_module(NATIVE_MODULE)
    except Exception as exc:  # noqa: BLE001 - any import failure means unavailable
        module = _import_from_build()
        if module is None:
            return None, f"compiled module not importable ({exc.__class__.__name__})"
    try:
        reported = module.versions()
    except Exception as exc:  # noqa: BLE001
        return None, f"versions() failed ({exc.__class__.__name__})"
    reason = handshake(dict(reported))
    if reason:
        return None, reason
    return module, ""


_module, _reason = _load()


def ready() -> bool:
    """True only when the compiled module exists and its rules are ported (docs/15)."""
    return available() and ENGINE_READY


def available() -> bool:
    """True when the compiled module is importable and version-compatible."""
    return _module is not None


def unavailable_reason() -> str:
    """Why the native module is unavailable (empty when it is available)."""
    return _reason


def versions() -> dict[str, str] | None:
    """Version strings the compiled module reports, or None when it is unavailable."""
    if _module is None:
        return None
    return dict(_module.versions())


def requested_choice(requested: str | None) -> str:
    """The documented order: explicit argument, then the environment, then ``auto``."""
    choice = requested if requested is not None else "auto"
    if choice not in BACKENDS:
        raise BackendError(f"unknown backend {choice!r}; expected one of {', '.join(BACKENDS)}")
    if choice != "auto":
        return choice
    env_choice = os.environ.get(ENV_VAR, "")
    if env_choice in ("py", "native"):
        return env_choice
    if env_choice not in ("", "auto"):
        raise BackendError(f"unknown backend {env_choice!r} in {ENV_VAR}; expected py or native")
    return "auto"


def resolve_backend(requested: str | None = None) -> str:
    """Resolve ``py`` or ``native``. ``auto`` picks native only once the port is ready."""
    choice = requested_choice(requested)
    if choice == "py":
        return "py"
    if choice == "auto":
        return "native" if (available() and ENGINE_READY) else "py"
    if not available():
        raise BackendUnavailable("native", _reason or "compiled module absent")
    if not ENGINE_READY:
        raise BackendUnavailable("native", "engine rules are not ported yet (steps 17 to 20)")
    return "native"


__all__ = [
    "BACKENDS",
    "BUILD_DIRS",
    "ENGINE_READY",
    "ready",
    "ENV_VAR",
    "REQUIRED_VERSIONS",
    "available",
    "handshake",
    "requested_choice",
    "resolve_backend",
    "unavailable_reason",
    "versions",
]
