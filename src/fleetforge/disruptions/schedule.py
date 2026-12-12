"""Schedule generation (docs/06 section 4). Independent of world state and controllers."""

from __future__ import annotations

import dataclasses

from fleetforge.catalogue.entities import EVENT_TYPE_NAMES, FIXED_SEVERITY_TYPES
from fleetforge.catalogue.targets import TargetSpace
from fleetforge.rng import STREAM_MARK, STREAM_ONSET, draw_mod
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.models import Scenario, default_band
from fleetforge.world.events import SOURCE_GENERATOR, SOURCE_SCRIPTED, Event

ONSET_MODULUS = 1_000_000
SENSOR_AGENTS = 7


def resolved_bands(scenario: Scenario) -> list[tuple[int, int, int, int]]:
    """Severity low/high and duration low/high per type, scenario bands winning."""
    bands = []
    for index, name in enumerate(EVENT_TYPE_NAMES):
        band = scenario.disruptions.bands.get(name)
        if band is None:
            bands.append(default_band(index))
        else:
            bands.append(
                (band.severity_low, band.severity_high, band.duration_low, band.duration_high)
            )
    return bands


def target_space(scenario: Scenario) -> TargetSpace:
    """Event target space of the scenario's layout (docs/06 section 3)."""
    return layout_for(scenario.layout).target_space()


def scripted_events(scenario: Scenario) -> list[Event]:
    """Turn the scenario's scripted events into event records (ids assigned later)."""
    bands = resolved_bands(scenario)
    horizon = scenario.horizon
    space = target_space(scenario)
    events: list[Event] = []
    for index, scripted in enumerate(scenario.disruptions.scripted):
        type_index = EVENT_TYPE_NAMES.index(scripted.type)
        severity_low, severity_high = bands[type_index][0], bands[type_index][1]
        severity = scripted.severity
        if severity is None:
            severity = (severity_low + severity_high) // 2
        events.append(
            Event(
                event_id=-(index + 1),
                type=type_index,
                target=space.index(scripted.target),
                onset=scripted.onset,
                end=min(scripted.onset + scripted.duration, horizon),
                severity=severity,
                source=SOURCE_SCRIPTED,
                agents=scripted.agents or 0,
            )
        )
    return events


def generate_schedule(scenario: Scenario) -> list[Event]:
    """Generate the full event schedule and assign ids in documentation order."""
    horizon = scenario.horizon
    bands = resolved_bands(scenario)
    events = scripted_events(scenario)
    space = target_space(scenario)
    generated: list[Event] = []
    seed = scenario.seeds.events
    disruptions = scenario.disruptions
    for tick in range(disruptions.warmup, horizon):
        for type_index, name in enumerate(EVENT_TYPE_NAMES):
            rate = disruptions.rates_ppm.get(name, 0)
            if rate == 0:
                continue
            if draw_mod(seed, STREAM_ONSET, ONSET_MODULUS, type_index, tick) >= rate:
                continue
            candidate = _build_candidate(scenario, space, bands, type_index, tick, seed)
            if not _accept(
                candidate,
                events + generated,
                generated,
                disruptions.max_concurrent,
                disruptions.cooldown,
                space,
            ):
                continue
            generated.append(candidate)
    return _assign_ids(events + generated)


def _build_candidate(
    scenario: Scenario,
    space: TargetSpace,
    bands: list[tuple[int, int, int, int]],
    type_index: int,
    tick: int,
    seed: int,
) -> Event:
    severity_low, severity_high, duration_low, duration_high = bands[type_index]
    targets = space.eligible(type_index)
    target = targets[draw_mod(seed, STREAM_MARK, len(targets), type_index, tick, 0)]
    if type_index in FIXED_SEVERITY_TYPES:
        severity = severity_low
    else:
        severity = severity_low + draw_mod(
            seed, STREAM_MARK, severity_high - severity_low + 1, type_index, tick, 1
        )
    duration = duration_low + draw_mod(
        seed, STREAM_MARK, duration_high - duration_low + 1, type_index, tick, 2
    )
    agents = 0
    if type_index == 6:
        agents = 1 + draw_mod(seed, STREAM_MARK, SENSOR_AGENTS, type_index, tick, 3)
    return Event(
        event_id=-1,
        type=type_index,
        target=target,
        onset=tick,
        end=min(tick + duration, scenario.horizon),
        severity=severity,
        source=SOURCE_GENERATOR,
        agents=agents,
    )


def _accept(
    candidate: Event,
    existing: list[Event],
    generated: list[Event],
    max_concurrent: int,
    cooldown: int,
    space: TargetSpace,
) -> bool:
    for event in existing:
        if event.target != candidate.target:
            continue
        if candidate.onset >= event.end + cooldown or candidate.end + cooldown <= event.onset:
            continue
        return False
    span_start, span_end = candidate.onset, candidate.end
    for tick in range(span_start, span_end):
        active = sum(1 for event in generated if event.onset <= tick < event.end)
        if active >= max_concurrent:
            return False
    if candidate.type == 4 and space.amr_count == 2:
        other = _other_amr(candidate.target, space)
        for event in existing:
            if (
                event.type == 4
                and event.target == other
                and candidate.onset < event.end
                and event.onset < candidate.end
            ):
                return False
    return True


def _other_amr(target: int, space: TargetSpace) -> int:
    """The other AMR's target in a two-AMR fleet (docs/06 section 4)."""
    return space.amr_target(1 if target == space.amr_target(0) else 0)


def _assign_ids(events: list[Event]) -> list[Event]:
    ordered = sorted(events, key=lambda event: (event.onset, event.type, event.target))
    return [dataclasses.replace(event, event_id=index) for index, event in enumerate(ordered)]


__all__ = ["generate_schedule", "resolved_bands", "scripted_events", "target_space"]
