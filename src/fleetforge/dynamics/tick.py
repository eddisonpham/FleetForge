"""Tick assembly in the exact order of docs/04 section 6 (steps 1 to 8)."""

from __future__ import annotations

from dataclasses import dataclass, field

from fleetforge.catalogue.entities import agent_names
from fleetforge.dynamics.amr import resolve_amr
from fleetforge.dynamics.assembly import update_assembly
from fleetforge.dynamics.belts import advance_belts, update_processors
from fleetforge.dynamics.claw import update_claw
from fleetforge.dynamics.demand import apply_demand
from fleetforge.dynamics.masks import masks
from fleetforge.dynamics.rewards import reward_components, scalars
from fleetforge.dynamics.van import update_van
from fleetforge.scenario.models import Scenario
from fleetforge.world.state import World

NOOP = 0


@dataclass(slots=True)
class StepOutcome:
    """Everything one tick produces, before observations and events are refreshed."""

    executed: list[int] = field(default_factory=list)
    valid: list[bool] = field(default_factory=list)
    penalized: list[bool] = field(default_factory=list)
    rewards: list[int] = field(default_factory=list)
    components: list[list[int]] = field(default_factory=list)
    truncated: bool = False
    started: list[int] = field(default_factory=list)
    ended: list[int] = field(default_factory=list)


def sanitize(world: World, actions: dict[str, int]) -> tuple[list[int], list[bool], list[bool]]:
    """Force invalid and unavailable actions to NOOP; report mask validity and penalties."""
    current = masks(world)
    names = agent_names(len(world.amrs), len(world.claws))
    executed: list[int] = []
    valid: list[bool] = []
    penalized: list[bool] = []
    for agent in names:
        action = int(actions.get(agent, NOOP))
        mask = current[agent]
        in_range = 0 <= action < len(mask)
        action_valid = in_range and mask[action]
        index = -1 if agent.startswith("claw_") else int(agent.split("_", 1)[1])
        unavailable = index >= 0 and bool((world.overlays.amr_unavail >> index) & 1)
        chosen = action if in_range and action_valid else NOOP
        if unavailable:
            chosen = NOOP
            penalized.append(False)
        else:
            penalized.append(not action_valid)
        executed.append(chosen)
        valid.append(action_valid)
    return executed, valid, penalized


def apply_tick(
    world: World, scenario: Scenario, world_seed: int, actions: dict[str, int]
) -> StepOutcome:
    """Run the tick contract in order, mutating ``world`` in place."""
    before = world.counters.as_dict()
    executed, valid, penalized = sanitize(world, actions)
    world.counters.bump("invalid_actions", sum(1 for flag in penalized if flag))

    names = agent_names(len(world.amrs), len(world.claws))
    harness = dict(zip(names, executed, strict=True))

    apply_demand(world, scenario, world_seed)
    for index in range(len(world.claws)):
        update_claw(world, index, harness[f"claw_{index}"], world_seed)
    update_assembly(world)
    for index in range(len(world.amrs)):
        resolve_amr(world, index, harness[f"amr_{index}"])
    update_van(world)
    advance_belts(world)
    update_processors(world)

    components = reward_components(world, before, penalized)
    world.tick += 1
    truncated = world.tick >= scenario.horizon
    return StepOutcome(
        executed=executed,
        valid=valid,
        penalized=penalized,
        rewards=scalars(components),
        components=components,
        truncated=truncated,
    )


__all__ = ["StepOutcome", "apply_tick", "sanitize"]
