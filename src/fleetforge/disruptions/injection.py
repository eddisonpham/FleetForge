"""Human event injection (docs/06 section 5)."""

from __future__ import annotations

from fleetforge.catalogue.entities import EVENT_TYPE_NAMES, FIXED_SEVERITY_TYPES
from fleetforge.catalogue.targets import TargetSpace, UnknownTarget
from fleetforge.errors import InjectionError
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.models import Scenario, severity_range
from fleetforge.world.events import HUMAN_EVENT_ID_BASE, SOURCE_GENERATOR, SOURCE_HUMAN, Event

REASON_BAD_TYPE = "bad_type"
REASON_BAD_TARGET = "ineligible_target"
REASON_BAD_DURATION = "bad_duration"
REASON_BAD_SEVERITY = "bad_severity"
REASON_BAD_AGENTS = "bad_agents"
REASON_OVERLAP = "overlap"
REASON_AMR_EXCLUSIVE = "amr_exclusive"


def default_severity(scenario: Scenario, type_index: int) -> int:
    """Midpoint of the type's resolved severity band, integer division."""
    name = EVENT_TYPE_NAMES[type_index]
    band = scenario.disruptions.bands.get(name)
    if band is None:
        low, high = severity_range(type_index)
        if type_index in FIXED_SEVERITY_TYPES:
            return low
        return (low + high) // 2
    return (band.severity_low + band.severity_high) // 2


def inject(
    scenario: Scenario,
    schedule: list[Event],
    tick: int,
    type_name: str,
    target_name: str,
    duration: int,
    severity: int | None = None,
    agents: int | None = None,
    space: TargetSpace | None = None,
) -> Event:
    """Validate and build a human event for the current tick, or raise ``InjectionError``.

    ``space`` is the layout's target space; without it the layout's own space is used.
    """
    if type_name not in EVENT_TYPE_NAMES:
        raise InjectionError(REASON_BAD_TYPE)
    type_index = EVENT_TYPE_NAMES.index(type_name)
    if space is None:
        space = layout_for(scenario.layout).target_space()
    try:
        target_index = space.index(target_name)
    except UnknownTarget as exc:
        raise InjectionError(REASON_BAD_TARGET) from exc
    if target_index not in space.eligible(type_index):
        raise InjectionError(REASON_BAD_TARGET)
    if duration < 1 or tick >= scenario.horizon:
        raise InjectionError(REASON_BAD_DURATION)
    resolved_severity = default_severity(scenario, type_index) if severity is None else severity
    low, high = severity_range(type_index)
    if not low <= resolved_severity <= high:
        raise InjectionError(REASON_BAD_SEVERITY)
    if type_index == 6:
        if agents is None:
            raise InjectionError(REASON_BAD_AGENTS)
        if not 1 <= agents <= 7:
            raise InjectionError(REASON_BAD_AGENTS)
    else:
        agents = 0
    end = min(tick + duration, scenario.horizon)
    for event in schedule:
        if event.target != target_index:
            continue
        if tick < event.end and event.onset < end:
            raise InjectionError(REASON_OVERLAP)
    if type_index == 4 and space.amr_count == 2:
        other = space.amr_target(1 if target_index == space.amr_target(0) else 0)
        for event in schedule:
            if event.type == 4 and event.target == other and tick < event.end and event.onset < end:
                raise InjectionError(REASON_AMR_EXCLUSIVE)
    human_count = sum(1 for event in schedule if event.source == SOURCE_HUMAN)
    return Event(
        event_id=HUMAN_EVENT_ID_BASE + human_count,
        type=type_index,
        target=target_index,
        onset=tick,
        end=end,
        severity=resolved_severity,
        source=SOURCE_HUMAN,
        agents=agents,
    )


def sort_events(events: list[Event]) -> list[Event]:
    """Order: onset, type, target, with human events after scheduled ones at equal onset."""
    return sorted(
        events,
        key=lambda event: (
            event.onset,
            event.type,
            event.target,
            event.source == SOURCE_HUMAN,
            event.event_id,
        ),
    )


__all__ = [
    "REASON_AMR_EXCLUSIVE",
    "REASON_BAD_AGENTS",
    "REASON_BAD_DURATION",
    "REASON_BAD_SEVERITY",
    "REASON_BAD_TARGET",
    "REASON_BAD_TYPE",
    "REASON_OVERLAP",
    "SOURCE_GENERATOR",
    "default_severity",
    "inject",
    "sort_events",
]
