"""Domain errors: every public failure mode derives from :class:`FleetForgeError`."""

from __future__ import annotations


class FleetForgeError(Exception):
    """Base class for all FleetForge domain errors."""


class ScenarioError(FleetForgeError):
    """A scenario failed validation (docs/09 section 6)."""

    def __init__(self, message: str, path: str = "", rule: str = "") -> None:
        self.path = path
        self.rule = rule
        full = f"{path}: {message}" if path else message
        super().__init__(full)


class InjectionError(FleetForgeError):
    """A human event injection was rejected (docs/06 section 5)."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class EpisodeError(FleetForgeError):
    """An episode folder is missing, malformed or unsupported."""


class SimulationError(FleetForgeError):
    """An internal simulation contract was violated."""


class BackendError(FleetForgeError):
    """A simulation backend could not be used."""


class BackendUnavailable(BackendError):
    """The requested backend is not available, with a human-readable reason."""

    def __init__(self, backend: str, reason: str) -> None:
        self.backend = backend
        self.reason = reason
        super().__init__(f"backend {backend!r} unavailable: {reason}")


__all__ = [
    "BackendError",
    "BackendUnavailable",
    "EpisodeError",
    "FleetForgeError",
    "InjectionError",
    "ScenarioError",
    "SimulationError",
]
