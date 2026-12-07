"""Native bridge: availability, version handshake and backend selection (docs/15 section 10)."""

from __future__ import annotations

import importlib
import os
from types import ModuleType

from fleetforge.errors import BackendError, BackendUnavailable
from fleetforge.version import CATALOGUE_VERSION, SCHEMA_VERSION, SIMULATOR_VERSION

BACKENDS = ("auto", "py", "native")
ENV_VAR = "FLEETFORGE_BACKEND"


def _load() -> tuple[ModuleType | None, str]:
    try:
        module = importlib.import_module("fleetforge._native")
    except Exception as exc:  # noqa: BLE001 - any import failure means unavailable
        return None, f"compiled module not importable ({exc.__class__.__name__})"
    try:
        versions = module.versions()
    except Exception as exc:  # noqa: BLE001
        return None, f"versions() failed ({exc.__class__.__name__})"
    expected = (SIMULATOR_VERSION, CATALOGUE_VERSION, SCHEMA_VERSION)
    got = tuple(versions)
    if got != expected:
        return None, f"version mismatch: module {got!r}, package {expected!r}"
    return module, ""


_module, _reason = _load()


def available() -> bool:
    """True when the compiled module is importable and version-compatible."""
    return _module is not None


def unavailable_reason() -> str:
    """Why the native module is unavailable (empty when it is available)."""
    return _reason


def versions() -> tuple[str, str, int] | None:
    """Version strings reported by the compiled module, or None."""
    return (SIMULATOR_VERSION, CATALOGUE_VERSION, SCHEMA_VERSION) if _module else None


def resolve_backend(requested: str | None = None) -> str:
    """Resolve ``py`` or ``native`` from the argument, then the environment, then auto."""
    choice = requested
    if choice is None or choice == "auto":
        env_choice = os.environ.get(ENV_VAR)
        choice = env_choice if env_choice in ("py", "native") else "auto"
    if choice not in BACKENDS:
        raise BackendError(f"unknown backend {choice!r}; expected one of {', '.join(BACKENDS)}")
    if choice in ("auto", "native"):
        if available():
            return "native"
        if choice == "native":
            raise BackendUnavailable("native", _reason or "compiled module absent")
    return "py"


__all__ = [
    "BACKENDS",
    "ENV_VAR",
    "available",
    "resolve_backend",
    "unavailable_reason",
    "versions",
]
