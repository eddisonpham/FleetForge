"""Counterfactual replay and label computation (docs/07 section 8, docs/06 section 7)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.registry import make_controllers
from fleetforge.disruptions.labels import compute_labels, final_deltas
from fleetforge.recording.reader import read_episode
from fleetforge.recording.reconstruct import events_from_rows, physical_hash
from fleetforge.replay.exact import episode_scenario
from fleetforge.scenario.layouts import layout_for
from fleetforge.sim.simulator import Simulator

MODE_RECORDED = "recorded"
MODE_CONTROLLER_PREFIX = "controller:"


@dataclass(slots=True)
class RunTrace:
    """Physical state hashes and cumulative stage exits of one run."""

    hashes: list[str] = field(default_factory=list)
    exits: list[list[int]] = field(default_factory=lambda: [[], [], [], []])
    counters: dict[str, int] = field(default_factory=dict)


@dataclass(slots=True)
class CounterfactualResult:
    """Result of removing one event from a run."""

    event_id: int
    mode: str
    reference_controller: str
    first_divergence_tick: int | None
    labels: dict[str, Any]
    deltas: dict[str, int]
    ticks: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "mode": self.mode,
            "reference_controller": self.reference_controller,
            "first_divergence_tick": self.first_divergence_tick,
            "labels": self.labels,
            "deltas": self.deltas,
            "ticks": self.ticks,
        }


def parse_mode(mode: str) -> tuple[str, str | None]:
    """Split ``recorded`` or ``controller:<id>`` into (kind, controller id)."""
    if mode == MODE_RECORDED:
        return MODE_RECORDED, None
    if mode.startswith(MODE_CONTROLLER_PREFIX):
        return MODE_CONTROLLER_PREFIX.rstrip(":"), mode[len(MODE_CONTROLLER_PREFIX) :]
    raise ValueError(f"unknown counterfactual mode {mode!r}")


def replay_counterfactual(
    path: Path | str, remove: int, mode: str = MODE_RECORDED
) -> CounterfactualResult:
    """Remove one event and compare the run with the full run."""
    episode = read_episode(path)
    scenario = episode_scenario(path)
    events = events_from_rows(episode.events)
    target_event = next((event for event in events if event.event_id == remove), None)
    if target_event is None:
        raise ValueError(f"no event with id {remove}")
    kind, controller_id = parse_mode(mode)
    if kind == MODE_RECORDED:
        actions = _recorded_actions(episode)
        full = _simulate(scenario, events, actions)
        counter = _simulate(scenario, [e for e in events if e.event_id != remove], actions)
        controller_name = "recorded"
    else:
        assert controller_id is not None
        full = _simulate(scenario, events, None, controller_id)
        counter = _simulate(
            scenario, [e for e in events if e.event_id != remove], None, controller_id
        )
        controller_name = controller_id
    divergence = _first_divergence(full.hashes, counter.hashes)
    labels = compute_labels(
        full.exits,
        counter.exits,
        target_event,
        scenario.horizon,
        layout_for(scenario.layout).target_space(),
    )
    deltas = final_deltas(full.counters, counter.counters)
    return CounterfactualResult(
        event_id=remove,
        mode=mode,
        reference_controller=controller_name,
        first_divergence_tick=divergence,
        labels=labels,
        deltas=deltas,
        ticks=len(full.hashes) - 1,
    )


def labels_for_all(path: Path | str, mode: str = MODE_RECORDED) -> list[dict[str, Any]]:
    """Counterfactual labels for every event in an episode."""
    episode = read_episode(path)
    rows = []
    for row in episode.events:
        result = replay_counterfactual(path, int(row["event_id"]), mode)
        payload = result.as_dict()
        payload.update(payload.pop("labels"))
        payload.pop("deltas")
        payload["delta_delivered"] = result.deltas["delta_delivered"]
        payload["delta_rejected"] = result.deltas["delta_rejected"]
        payload["delta_dropped"] = result.deltas["delta_dropped"]
        payload["event_type"] = row["type"]
        payload["target"] = row["target"]
        rows.append(payload)
    out = Path(path) / "labels.json"
    out.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n", "utf-8")
    return rows


def _recorded_actions(episode: Any) -> dict[int, dict[str, int]]:
    actions: dict[int, dict[str, int]] = {}
    for row in episode.agent_steps:
        actions.setdefault(int(row["tick"]), {})[str(row["agent"])] = int(row["action"])
    return actions


def _simulate(
    scenario: Any,
    events: list[Any],
    actions: dict[int, dict[str, int]] | None,
    controller_id: str | None = None,
) -> RunTrace:
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts))
    sim = Simulator(scenario)
    sim.load_schedule(events)
    controllers = None
    if actions is None:
        assert controller_id is not None
        controllers = make_controllers(names, controller_id, scenario.seeds.controller, layout)
    trace = RunTrace()
    trace.hashes.append(physical_hash(sim.world, sim.events))
    _append_exits(trace, sim)
    for tick in range(scenario.horizon):
        if actions is not None:
            joint = actions.get(tick, dict.fromkeys(names, 0))
        else:
            assert controllers is not None
            observations = sim.observations()
            masks = sim.masks()
            joint = {
                agent: controllers[agent].act(observations[agent], masks[agent], tick)
                for agent in names
            }
        result = sim.step(joint)
        trace.hashes.append(physical_hash(sim.world, sim.events))
        _append_exits(trace, sim)
        if result.truncated:
            break
    trace.counters = sim.counters()
    return trace


def _append_exits(trace: RunTrace, sim: Simulator) -> None:
    for stage, value in enumerate(sim.stage_exits()):
        trace.exits[stage].append(value)


def _first_divergence(full: list[str], counter: list[str]) -> int | None:
    for tick in range(min(len(full), len(counter))):
        if full[tick] != counter[tick]:
            return tick
    if len(full) != len(counter):
        return min(len(full), len(counter))
    return None


__all__ = [
    "CounterfactualResult",
    "MODE_RECORDED",
    "RunTrace",
    "labels_for_all",
    "parse_mode",
    "physical_hash",
    "replay_counterfactual",
]
