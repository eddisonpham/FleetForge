"""Cross-field scenario validation with explicit field paths (docs/09 section 6)."""

from __future__ import annotations

from fleetforge.catalogue.entities import EVENT_TYPE_NAMES
from fleetforge.catalogue.targets import TargetSpace, UnknownTarget
from fleetforge.errors import ScenarioError
from fleetforge.scenario.layouts import layout_for, validate_layout
from fleetforge.scenario.models import Band, Scenario, ScriptedEvent, severity_range

AGENT_IDS = (
    *(f"amr_{index}" for index in range(6)),
    *(f"claw_{index}" for index in range(3)),
)


def validate_cross_fields(scenario: Scenario) -> None:
    """Raise :class:`ScenarioError` for every cross-field rule the models cannot express."""
    layout = layout_for(scenario.layout)
    validate_layout(layout)
    space = layout.target_space()
    _check_warmup(scenario)
    for name, band in scenario.disruptions.bands.items():
        _check_band(name, band)
    for event in scenario.disruptions.scripted:
        _check_scripted(event, scenario.horizon, space)
    _check_scripted_overlaps(scenario.disruptions.scripted, space)
    _check_amr_rule(scenario.disruptions.scripted, space)
    for agent in scenario.controllers or {}:
        if agent not in AGENT_IDS:
            raise ScenarioError(f"unknown agent {agent!r}", path="controllers", rule="agents")


def _check_warmup(scenario: Scenario) -> None:
    if scenario.disruptions.warmup >= scenario.horizon:
        raise ScenarioError(
            "must be below horizon", path="disruptions.warmup", rule="below-horizon"
        )


def _check_band(name: str, band: Band) -> None:
    if band.severity_low > band.severity_high:
        raise ScenarioError(
            "severity_low must not exceed severity_high",
            path=f"disruptions.bands.{name}.severity_low",
            rule="band-order",
        )
    if band.duration_low > band.duration_high:
        raise ScenarioError(
            "duration_low must not exceed duration_high",
            path=f"disruptions.bands.{name}.duration_low",
            rule="band-order",
        )
    low, high = severity_range(EVENT_TYPE_NAMES.index(name))
    if not (low <= band.severity_low and band.severity_high <= high):
        raise ScenarioError(
            f"severity must lie within {low}..{high}",
            path=f"disruptions.bands.{name}",
            rule="severity-range",
        )


def _check_scripted(event: ScriptedEvent, horizon: int, space: TargetSpace) -> None:
    index = EVENT_TYPE_NAMES.index(event.type)
    try:
        target_index = space.index(event.target)
    except UnknownTarget as exc:
        raise ScenarioError(
            f"unknown target {event.target!r}", path="disruptions.scripted", rule="target"
        ) from exc
    if target_index not in space.eligible(index):
        raise ScenarioError(
            f"target {event.target!r} is not eligible for {event.type!r}",
            path="disruptions.scripted",
            rule="eligibility",
        )
    if event.onset >= horizon:
        raise ScenarioError(
            "onset must be below horizon", path="disruptions.scripted", rule="below-horizon"
        )
    if event.severity is not None:
        low, high = severity_range(index)
        if not low <= event.severity <= high:
            raise ScenarioError(
                f"severity must lie within {low}..{high} for {event.type!r}",
                path="disruptions.scripted",
                rule="severity-range",
            )
    if index == 6 and event.agents is None:
        raise ScenarioError(
            "sensor_dropout requires agents", path="disruptions.scripted", rule="agents"
        )
    if index != 6 and event.agents is not None:
        raise ScenarioError(
            "agents applies only to sensor_dropout", path="disruptions.scripted", rule="agents"
        )


def _check_scripted_overlaps(events: list[ScriptedEvent], space: TargetSpace) -> None:
    spans: dict[int, list[tuple[int, int]]] = {}
    for event in events:
        target_index = space.index(event.target)
        end = event.onset + event.duration
        for start, other_end in spans.get(target_index, []):
            if event.onset < other_end and start < end:
                raise ScenarioError(
                    f"two scripted events overlap on target {space.name(target_index)!r}",
                    path="disruptions.scripted",
                    rule="same-target",
                )
        spans.setdefault(target_index, []).append((event.onset, end))


def _check_amr_rule(events: list[ScriptedEvent], space: TargetSpace) -> None:
    if space.amr_count != 2:
        return
    spans: dict[int, list[tuple[int, int]]] = {}
    for event in events:
        if event.type != "amr_unavailable":
            continue
        target_index = space.index(event.target)
        end = event.onset + event.duration
        other = space.amr_target(1 if target_index == space.amr_target(0) else 0)
        for start, other_end in spans.get(other, []):
            if event.onset < other_end and start < end:
                raise ScenarioError(
                    "both AMRs may not be unavailable together",
                    path="disruptions.scripted",
                    rule="amr-exclusive",
                )
        spans.setdefault(target_index, []).append((event.onset, end))


__all__ = ["validate_cross_fields"]
