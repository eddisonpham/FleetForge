"""FleetForge: deterministic material-handling simulator (Release 0.1).

The package root stays light; public names are imported lazily so that submodules can
import ``fleetforge.errors`` and ``fleetforge.version`` without a circular import.
"""

from __future__ import annotations

from typing import Any

from fleetforge.version import CATALOGUE_VERSION, SCHEMA_VERSION, SIMULATOR_VERSION

_LAZY: dict[str, tuple[str, str]] = {
    "Simulator": ("fleetforge.sim", "Simulator"),
    "load_scenario": ("fleetforge.scenario", "load_scenario"),
    "list_presets": ("fleetforge.scenario", "list_presets"),
    "run_episode": ("fleetforge.runner", "run_episode"),
    "read_episode": ("fleetforge.recording", "read_episode"),
    "validate_episode": ("fleetforge.replay", "validate_episode"),
    "replay_exact": ("fleetforge.replay", "replay_exact"),
    "replay_counterfactual": ("fleetforge.replay", "replay_counterfactual"),
    "FleetForgeParallelEnv": ("fleetforge.envs", "FleetForgeParallelEnv"),
}

__all__ = [
    "CATALOGUE_VERSION",
    "SCHEMA_VERSION",
    "SIMULATOR_VERSION",
    *_LAZY,
]


def __getattr__(name: str) -> Any:
    if name in _LAZY:
        module_name, attribute = _LAZY[name]
        import importlib

        module = importlib.import_module(module_name)
        value = getattr(module, attribute)
        globals()[name] = value
        return value
    raise AttributeError(f"module 'fleetforge' has no attribute {name!r}")
