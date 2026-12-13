"""Observation builders for levels O0, O1 and O2 (docs/05 section 4)."""

from __future__ import annotations

from collections.abc import Mapping

from fleetforge.catalogue.entities import (
    CLAW_HOLDING,
    CLAW_RELEASING,
    CLAW_TRANSFERRING,
    agent_names,
    amr_index,
)
from fleetforge.observation.history import (
    SNAP_AMR0_CARRYING,
    SNAP_AMR0_X,
    SNAP_AMR0_Y,
    SNAP_AMR1_X,
    SNAP_AMR1_Y,
    SNAP_BELT_COUNT,
    SNAP_BELT_END_COUNT,
    SNAP_BELT_END_OCCUPIED,
    SNAP_BELT_ENTRY_FREE,
    SNAP_CLAW_PHASE,
    SNAP_DELIVERED,
    SNAP_INFEED,
    SNAP_STAGING,
    SNAP_STAGING_FREE,
    History,
)
from fleetforge.observation.layout import AMR_OBS_LENGTH, CLAW_OBS_LENGTH
from fleetforge.rng import STREAM_SENSOR, draw_mod
from fleetforge.scenario.models import Scenario
from fleetforge.world.events import Event
from fleetforge.world.state import World

MISSING = -1
MISSING_PERMILLE = 100
ORACLE_TARGETS = 7

# (observation index, snapshot index) for AMR remote fields, in layout order.
AMR_REMOTE_MAP = {
    9: None,
    10: None,
    11: None,
    12: SNAP_INFEED,
    13: SNAP_BELT_COUNT,
    14: SNAP_BELT_END_COUNT,
    15: SNAP_CLAW_PHASE,
    16: SNAP_STAGING,
    17: SNAP_BELT_END_OCCUPIED,
    18: SNAP_BELT_ENTRY_FREE,
    19: SNAP_DELIVERED,
}
CLAW_REMOTE_MAP = {
    5: SNAP_BELT_END_COUNT,
    6: SNAP_BELT_COUNT,
    7: SNAP_STAGING,
    8: SNAP_STAGING_FREE,
    9: SNAP_INFEED,
    10: SNAP_AMR0_X,
    11: SNAP_AMR0_Y,
    12: SNAP_AMR1_X,
    13: SNAP_AMR1_Y,
}


def build_observations(
    world: World,
    scenario: Scenario,
    history: History,
    sensor_seed: int,
    active_events: list[Event],
) -> dict[str, list[int]]:
    """Observation vector for every agent at the current tick and scenario level."""
    return {
        agent: build_observation(world, scenario, agent, history, sensor_seed, active_events)
        for agent in agent_names(len(world.amrs), len(world.claws))
    }


def build_observation(
    world: World,
    scenario: Scenario,
    agent: str,
    history: History,
    sensor_seed: int,
    active_events: list[Event],
) -> list[int]:
    """Build one agent's observation at the scenario's level."""
    level = scenario.observation_level
    tick = world.tick
    if agent.startswith("claw_"):
        index = int(agent.split("_", 1)[1])
        vector = _claw_local(world, scenario, index)
        remote = CLAW_REMOTE_MAP
        remote_values = _remote_values(world, history, level, 2, 5, 9, sensor_seed, tick, remote)
        vector.extend(remote_values)
        vector.extend(_oracle_block(active_events, level))
        assert len(vector) == CLAW_OBS_LENGTH
        return vector
    index = amr_index(agent)
    vector = _amr_local(world, scenario, index)
    vector.extend(_amr_remote(world, history, level, index, sensor_seed, tick))
    vector.extend(_oracle_block(active_events, level))
    assert len(vector) == AMR_OBS_LENGTH
    return vector


def _tick_permille(world: World, scenario: Scenario) -> int:
    return world.tick * 1000 // scenario.horizon


def _amr_local(world: World, scenario: Scenario, index: int) -> list[int]:
    amr = world.amrs[index]
    carrying = 0
    if amr.carrying >= 0:
        carrying = 2 if world.boxes[amr.carrying].processed else 1
    cell = (amr.x, amr.y)
    layout = world.layout
    return [
        _tick_permille(world, scenario),
        amr.x,
        amr.y,
        carrying,
        (world.overlays.amr_unavail >> index) & 1,
        1 if cell in layout.pick_cells() else 0,
        1 if cell == layout.belt_load else 0,
        1 if cell in layout.staging_pick_cells() else 0,
        1 if cell == layout.shelf_drop else 0,
    ]


def _amr_remote(
    world: World, history: History, level: int, index: int, sensor_seed: int, tick: int
) -> list[int]:
    # AMRs 0 and 1 observe each other; extra AMRs observe the lead supplier (D-022).
    peer = 1 - index if index < 2 else 0
    snapshot = history.delayed(tick) if level == 2 else history.at(tick)
    values = [
        snapshot[SNAP_AMR0_X + peer * 3],
        snapshot[SNAP_AMR0_Y + peer * 3],
        snapshot[SNAP_AMR0_CARRYING + peer * 3],
    ]
    base_index = index
    values.extend(
        snapshot[key]
        for key in (
            SNAP_INFEED,
            SNAP_BELT_COUNT,
            SNAP_BELT_END_COUNT,
            SNAP_CLAW_PHASE,
            SNAP_STAGING,
            SNAP_BELT_END_OCCUPIED,
            SNAP_BELT_ENTRY_FREE,
            SNAP_DELIVERED,
        )
    )
    return _apply_dropout(values, world, level, base_index, sensor_seed, tick, list(range(9, 20)))


def _remote_values(
    world: World,
    history: History,
    level: int,
    agent_index: int,
    first_index: int,
    count: int,
    sensor_seed: int,
    tick: int,
    mapping: Mapping[int, int | None],
) -> list[int]:
    snapshot = history.delayed(tick) if level == 2 else history.at(tick)
    values = []
    for index in mapping:
        source = mapping[index]
        values.append(MISSING if source is None else snapshot[source])
    return _apply_dropout(
        values,
        world,
        level,
        agent_index,
        sensor_seed,
        tick,
        list(range(first_index, first_index + count)),
    )


def _apply_dropout(
    values: list[int],
    world: World,
    level: int,
    agent_index: int,
    sensor_seed: int,
    tick: int,
    field_indices: list[int],
) -> list[int]:
    if level == 0:
        return values
    if (world.overlays.sensor_mask >> agent_index) & 1:
        return [MISSING] * len(values)
    if level != 2:
        return values
    return [
        MISSING
        if draw_mod(sensor_seed, STREAM_SENSOR, 1000, agent_index, field_index, tick)
        < MISSING_PERMILLE
        else value
        for value, field_index in zip(values, field_indices, strict=True)
    ]


def _claw_local(world: World, scenario: Scenario, index: int) -> list[int]:
    claw = world.claws[index]
    holding = claw.phase in (CLAW_HOLDING, CLAW_TRANSFERRING, CLAW_RELEASING)
    output = world.output_belt(index)
    return [
        _tick_permille(world, scenario),
        claw.phase,
        claw.timer,
        1 if holding else 0,
        1 if output.slots and output.slots[world.layout.claw_pick_slot(index)] >= 0 else 0,
    ]


def _oracle_block(active_events: list[Event], level: int) -> list[int]:
    if level != 0:
        return [0] * (2 * ORACLE_TARGETS)
    flags = [0] * ORACLE_TARGETS
    severities = [0] * ORACLE_TARGETS
    for event in active_events:
        flags[event.target] = 1
        severities[event.target] = event.severity
    return [*flags, *severities]


__all__ = [
    "AMR_REMOTE_MAP",
    "CLAW_REMOTE_MAP",
    "MISSING",
    "build_observation",
    "build_observations",
]
