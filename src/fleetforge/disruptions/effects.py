"""Event activation and overlay computation (docs/06 section 2, docs/04 section 6)."""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    BELT_NOMINAL_SPEED,
    NEUTRAL_DEMAND_MULT,
    NEUTRAL_GRASP_FAIL,
    NEUTRAL_PAYLOAD_DROP,
)
from fleetforge.world.events import Event
from fleetforge.world.state import Overlays, World


def compute_overlays(active_events: list[Event], belt_count: int) -> tuple[Overlays, list[int]]:
    """Overlay values implied by the active events, plus one speed per conveyor line.

    The two conveyor targets address the ends of the chain: ``belt_a`` is the supply line
    (index 0) and ``belt_b`` is the output line feeding the claw (last index). With a single
    line both targets address that line.
    """
    overlays = Overlays(
        grasp_fail=NEUTRAL_GRASP_FAIL,
        payload_drop=NEUTRAL_PAYLOAD_DROP,
        demand_mult=NEUTRAL_DEMAND_MULT,
    )
    speeds = [BELT_NOMINAL_SPEED] * belt_count
    for event in active_events:
        if event.type in (0, 1):
            index = 0 if event.target == 0 else belt_count - 1
            speeds[index] = event.severity
        elif event.type == 2:
            overlays.grasp_fail = event.severity
        elif event.type == 3:
            overlays.payload_drop = event.severity
        elif event.type == 4:
            overlays.amr_unavail |= 1 << (event.target - 3)
        elif event.type == 5:
            overlays.demand_mult = event.severity
        elif event.type == 6:
            overlays.sensor_mask = event.agents
    return overlays, speeds


def active_on(schedule: list[Event], tick: int) -> list[Event]:
    """Events active on ``tick`` (onset inclusive, end exclusive)."""
    return [event for event in schedule if event.onset <= tick < event.end]


def refresh(world: World, schedule: list[Event], tick: int) -> tuple[list[int], list[int]]:
    """Activate and deactivate events for ``tick`` and recompute overlays."""
    started = sorted(event.event_id for event in schedule if event.onset == tick)
    ended = sorted(event.event_id for event in schedule if event.end == tick)
    active = active_on(schedule, tick)
    world.active_events = sorted(event.event_id for event in active)
    overlays, speeds = compute_overlays(active, len(world.belts))
    world.overlays.grasp_fail = overlays.grasp_fail
    world.overlays.payload_drop = overlays.payload_drop
    world.overlays.amr_unavail = overlays.amr_unavail
    world.overlays.demand_mult = overlays.demand_mult
    world.overlays.sensor_mask = overlays.sensor_mask
    for belt, speed in zip(world.belts, speeds, strict=True):
        belt.speed = speed
    return started, ended


__all__ = ["active_on", "compute_overlays", "refresh"]
