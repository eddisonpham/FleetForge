"""Exact replay of a recorded episode (docs/07 section 7)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fleetforge.catalogue.entities import agent_names
from fleetforge.recording.reader import read_episode
from fleetforge.recording.reconstruct import events_from_rows
from fleetforge.scenario.layouts import layout_for, register_episode_layout
from fleetforge.scenario.presets import load_scenario
from fleetforge.sim.simulator import Simulator


@dataclass(slots=True)
class ReplayResult:
    """Result of comparing a fresh run with a recording."""

    ok: bool
    episode_id: str
    ticks_compared: int
    first_mismatch_tick: int | None = None
    field: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "episode_id": self.episode_id,
            "ticks_compared": self.ticks_compared,
            "first_mismatch_tick": self.first_mismatch_tick,
            "field": self.field,
        }


def episode_scenario(path: Path | str) -> Any:
    """Load the resolved scenario stored in an episode folder, restoring its layout."""
    register_episode_layout(Path(path))
    return load_scenario(str(Path(path) / "scenario.yaml"))


def replay_exact(path: Path | str) -> ReplayResult:
    """Re-run the recorded actions against the recorded schedule and compare everything."""
    episode = read_episode(path)
    episode_id = str(episode.manifest["episode_id"])
    scenario = episode_scenario(path)
    sim = Simulator(scenario)
    sim.load_schedule(events_from_rows(episode.events))
    trajectory = {int(row["tick"]): row for row in episode.trajectory}
    steps: dict[int, dict[str, dict[str, Any]]] = {}
    for row in episode.agent_steps:
        steps.setdefault(int(row["tick"]), {})[str(row["agent"])] = row
    names = agent_names(len(layout_for(scenario.layout).amr_starts))
    ticks = int(episode.manifest["ticks"])
    for tick in range(ticks + 1):
        expected = trajectory.get(tick)
        if expected is None:
            return ReplayResult(False, episode_id, tick, tick, "trajectory row missing")
        if sim.state_hash() != expected["state_hash"]:
            return ReplayResult(False, episode_id, tick, tick, "state_hash")
        if tick == ticks:
            break
        current = sim.observations()
        for agent in names:
            recorded = steps[tick][agent]["obs"]
            if list(current[agent]) != list(recorded):
                return ReplayResult(False, episode_id, tick, tick, f"obs[{agent}]")
        actions = {agent: int(steps[tick][agent]["action"]) for agent in names}
        sim.step(actions)
    return ReplayResult(True, episode_id, ticks)


__all__ = ["ReplayResult", "episode_scenario", "events_from_rows", "replay_exact"]
