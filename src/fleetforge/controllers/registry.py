"""Controller registry: ids to factories and action-source tags (docs/08 section 1)."""

from __future__ import annotations

from fleetforge.controllers.base import (
    Controller,
    StaticMap,
    default_static_map,
    static_map_for,
)
from fleetforge.controllers.dispatch import Dispatch
from fleetforge.controllers.fixed_roles import FixedRoles
from fleetforge.controllers.greedy_nearest import GreedyNearest
from fleetforge.controllers.human import Human
from fleetforge.controllers.idle import Idle
from fleetforge.controllers.pibt import Pibt
from fleetforge.controllers.random_valid import RandomValid
from fleetforge.controllers.recovery_aware import RecoveryAware
from fleetforge.errors import FleetForgeError
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, LayoutSpec

FACTORIES: dict[str, type[Controller]] = {
    Idle.id: Idle,
    RandomValid.id: RandomValid,
    Dispatch.id: Dispatch,
    FixedRoles.id: FixedRoles,
    GreedyNearest.id: GreedyNearest,
    RecoveryAware.id: RecoveryAware,
    Pibt.id: Pibt,
    Human.id: Human,
}

SOURCES = {controller_id: cls.source for controller_id, cls in FACTORIES.items()}


def list_controllers() -> list[dict[str, str]]:
    """Every controller id with its action source tag, in a fixed order."""
    order = (
        "dispatch",
        "fixed_roles",
        "greedy_nearest",
        "recovery_aware",
        "pibt",
        "random_valid",
        "idle",
        "human",
    )
    return [{"id": controller_id, "source": SOURCES[controller_id]} for controller_id in order]


def make_controller(
    controller_id: str,
    agent_id: str,
    static_map: StaticMap | None = None,
    seed: int = 0,
) -> Controller:
    """Build one controller for one agent."""
    if controller_id not in FACTORIES:
        raise FleetForgeError(f"unknown controller {controller_id!r}")
    factory = FACTORIES[controller_id]
    return factory(agent_id, static_map or default_static_map(), seed)


def make_controllers(
    agent_ids: tuple[str, ...],
    assignment: dict[str, str] | str,
    seed: int = 0,
    layout: LayoutSpec | None = None,
) -> dict[str, Controller]:
    """Build one controller per agent from a single id or a per-agent mapping."""
    static_map = static_map_for(layout or DEFAULT_LAYOUT)
    result = {}
    for agent_id in agent_ids:
        controller_id = assignment if isinstance(assignment, str) else assignment[agent_id]
        result[agent_id] = make_controller(controller_id, agent_id, static_map, seed)
    fleet = sum(1 for agent_id in agent_ids if not agent_id.startswith("claw"))
    for controller in result.values():
        # Controllers plan roles from the AMR count, which is configuration, not world state.
        controller.fleet_size = fleet
    return result


__all__ = ["FACTORIES", "SOURCES", "list_controllers", "make_controller", "make_controllers"]
