"""Episode runner: steps controllers against the simulator with an optional recorder."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.models import Scenario
from fleetforge.sim.simulator import Simulator, StepResult
from fleetforge.world.canonical import chain_next, chain_start


class RecorderProtocol(Protocol):
    """What the runner needs from a recorder (docs/03 layer 11)."""

    def begin(
        self,
        scenario: Scenario,
        simulator: Simulator,
        controller_ids: dict[str, str],
        controller_sources: dict[str, str] | None = None,
    ) -> None: ...

    def record_step(
        self,
        simulator: Simulator,
        observations: dict[str, list[int]],
        masks: dict[str, list[bool]],
        actions: dict[str, int],
        result: StepResult,
        state_hash: str | None = None,
    ) -> None: ...

    def finish(self, simulator: Simulator) -> Path: ...


@dataclass(slots=True)
class EpisodeResult:
    """Outcome of one episode: counters, chain digest and the episode folder."""

    ticks: int
    truncated: bool
    counters: dict[str, int] = field(default_factory=dict)
    chain_digest: str = ""
    path: Path | None = None
    episode_id: str | None = None
    reward_totals: dict[str, int] = field(default_factory=dict)
    events_total: int = 0

    def as_dict(self) -> dict[str, object]:
        return {
            "ticks": self.ticks,
            "truncated": self.truncated,
            "counters": dict(self.counters),
            "chain_digest": self.chain_digest,
            "episode_id": self.episode_id,
            "reward_totals": dict(self.reward_totals),
            "events_total": self.events_total,
        }


def run_episode(
    scenario: Scenario,
    controllers: dict[str, str] | str | None = None,
    recorder: RecorderProtocol | None = None,
    backend: str | None = None,
    compute_digest: bool = True,
) -> EpisodeResult:
    """Run one episode to the horizon with the given controllers."""
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts), len(layout.claw_specs()))
    supplied: dict[str, str] | str = controllers or scenario.controllers or "fixed_roles"
    if isinstance(supplied, dict):
        assignment: dict[str, str] | str = {
            agent: supplied.get(agent, "fixed_roles") for agent in names
        }
    else:
        assignment = supplied
    controller_map = make_controllers(names, assignment, scenario.seeds.controller, layout)
    controller_ids = {agent: controller_map[agent].id for agent in names}
    simulator = Simulator(scenario, backend)
    simulator.reset()
    if recorder is not None:
        sources = {agent: controller_map[agent].source for agent in names}
        recorder.begin(scenario, simulator, controller_ids, sources)
    seeds = (
        scenario.seeds.world,
        scenario.seeds.events,
        scenario.seeds.sensor,
        scenario.seeds.controller,
    )
    digest = chain_start(scenario.hash(), seeds) if compute_digest else ""
    rewards = dict.fromkeys(names, 0)
    while simulator.tick < scenario.horizon:
        observations = simulator.observations()
        masks = simulator.masks()
        actions = {
            agent: controller_map[agent].act(observations[agent], masks[agent], simulator.tick)
            for agent in names
        }
        result = simulator.step(actions)
        for agent in names:
            rewards[agent] += result.rewards[agent]
        tick_hash = simulator.state_hash() if compute_digest else None
        if recorder is not None:
            recorder.record_step(
                simulator, observations, masks, actions, result, state_hash=tick_hash
            )
        if tick_hash is not None:
            digest = chain_next(digest, tick_hash)
        if result.truncated:
            break
    path = recorder.finish(simulator) if recorder is not None else None
    episode_id = path.name if path is not None else None
    return EpisodeResult(
        ticks=simulator.tick,
        truncated=simulator.tick >= scenario.horizon,
        counters=simulator.counters(),
        chain_digest=digest,
        path=path,
        episode_id=episode_id,
        reward_totals=rewards,
        events_total=len(simulator.events),
    )


__all__ = ["EpisodeResult", "RecorderProtocol", "run_episode"]
