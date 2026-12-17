"""Controllers: decision makers that only see observations and masks (docs/03 layer 9)."""

from fleetforge.controllers.base import Controller, StaticMap, default_static_map
from fleetforge.controllers.fixed_roles import FixedRoles
from fleetforge.controllers.greedy_nearest import GreedyNearest
from fleetforge.controllers.human import Human
from fleetforge.controllers.idle import Idle
from fleetforge.controllers.pibt import Pibt
from fleetforge.controllers.random_valid import RandomValid
from fleetforge.controllers.recovery_aware import RecoveryAware
from fleetforge.controllers.registry import (
    FACTORIES,
    SOURCES,
    list_controllers,
    make_controller,
    make_controllers,
)

__all__ = [
    "Controller",
    "FACTORIES",
    "FixedRoles",
    "GreedyNearest",
    "Human",
    "Idle",
    "Pibt",
    "RandomValid",
    "RecoveryAware",
    "SOURCES",
    "StaticMap",
    "default_static_map",
    "list_controllers",
    "make_controller",
    "make_controllers",
]
