"""PettingZoo parallel environment (docs/09 section 4). Contains no rules."""

from __future__ import annotations

from typing import Any

import numpy as np
from gymnasium import spaces
from pettingzoo import ParallelEnv

from fleetforge.catalogue.entities import agent_names
from fleetforge.observation.layout import observation_length
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.models import Scenario, Seeds
from fleetforge.scenario.presets import load_scenario
from fleetforge.sim.simulator import Simulator

AMR_LENGTH = 34
CLAW_LENGTH = 28
# Fixed prefix, seven integers per conveyor line, four per AMR, plus the closing overlays.
STATE_LENGTH = 54


class FleetForgeParallelEnv(ParallelEnv):  # type: ignore[misc]
    """A thin adapter over :class:`Simulator` implementing the parallel API."""

    metadata: dict[str, Any] = {
        "name": "fleetforge_v0",
        "render_modes": [],
        "is_parallelizable": True,
        "description": "Deterministic material-handling fleet simulator",
    }

    def __init__(
        self,
        scenario: str | Scenario = "nominal",
        overrides: dict[str, Any] | None = None,
        observation_level: int | None = None,
        backend: str | None = None,
        render_mode: str | None = None,
    ) -> None:
        base = load_scenario(scenario, overrides) if isinstance(scenario, str) else scenario
        if observation_level is not None:
            base = base.model_copy(update={"observation_level": observation_level})
        self._base = base
        self._backend = backend
        self.render_mode = render_mode
        layout = layout_for(base.layout)
        self.possible_agents = list(agent_names(len(layout.amr_starts)))
        state_length = STATE_LENGTH + 7 * (len(layout.belts) - 2) + 4 * (len(layout.amr_starts) - 2)
        self.agents: list[str] = []
        self._sim = Simulator(base, backend)
        self.observation_spaces = {
            agent: spaces.Box(
                low=-1,
                high=1_000_000,
                shape=(observation_length(agent),),
                dtype=np.int32,
            )
            for agent in self.possible_agents
        }
        self.action_spaces = {
            agent: spaces.Discrete(3 if agent == "claw_0" else 7) for agent in self.possible_agents
        }
        self.state_space = spaces.Box(
            low=-1_000_000, high=1_000_000, shape=(state_length,), dtype=np.int32
        )
        self.reset()

    # -- PettingZoo API ----------------------------------------------------
    def observation_space(self, agent: str) -> spaces.Box:
        return self.observation_spaces[agent]

    def action_space(self, agent: str) -> spaces.Discrete:
        return self.action_spaces[agent]

    def reset(
        self, seed: int | None = None, options: dict[str, Any] | None = None
    ) -> tuple[dict[str, np.ndarray], dict[str, dict[str, Any]]]:
        scenario = self._base
        updates: dict[str, Any] = {}
        if seed is not None:
            updates["seeds"] = Seeds(world=seed, events=seed, sensor=seed, controller=seed)
        if options and isinstance(options.get("scenario_overrides"), dict):
            updates.update(options["scenario_overrides"])
        if updates:
            scenario = scenario.model_copy(update=updates)
        self._sim = Simulator(scenario, self._backend)
        payload = self._sim.reset()
        self.agents = list(self.possible_agents)
        observations = {
            agent: np.asarray(payload["observations"][agent], dtype=np.int32)
            for agent in self.agents
        }
        masks = payload["masks"]
        infos = {
            agent: self._info(agent, masks[agent], 0, True, [0] * 5, [], [])
            for agent in self.agents
        }
        return observations, infos

    def step(
        self, actions: dict[str, int]
    ) -> tuple[
        dict[str, np.ndarray],
        dict[str, float],
        dict[str, bool],
        dict[str, bool],
        dict[str, dict[str, Any]],
    ]:
        if not self.agents:
            return {}, {}, {}, {}, {}
        result = self._sim.step(actions)
        observations = {
            agent: np.asarray(result.observations[agent], dtype=np.int32) for agent in self.agents
        }
        rewards = {agent: result.rewards[agent] / 1000 for agent in self.agents}
        terminations = dict.fromkeys(self.agents, False)
        truncations = dict.fromkeys(self.agents, bool(result.truncated))
        infos = {
            agent: self._info(
                agent,
                result.masks[agent],
                result.executed[agent],
                result.valid[agent],
                result.components[agent],
                result.started,
                result.ended,
            )
            for agent in self.agents
        }
        if result.truncated:
            self.agents = []
        return observations, rewards, terminations, truncations, infos

    def state(self) -> np.ndarray:
        return np.asarray(self._sim.privileged_state(), dtype=np.int32)

    def render(self) -> None:
        """No rendering; the browser viewer is the visualization."""

    def close(self) -> None:
        self.agents = []

    # -- helpers -----------------------------------------------------------
    @staticmethod
    def _info(
        agent: str,
        mask: list[bool],
        executed: int,
        valid: bool,
        components: list[int],
        started: list[int],
        ended: list[int],
    ) -> dict[str, Any]:
        return {
            "action_mask": np.asarray(mask, dtype=np.int8),
            "executed_action": int(executed),
            "action_valid": bool(valid),
            "reward_components": [int(value) for value in components],
            "events_started": list(started),
            "events_ended": list(ended),
        }


__all__ = ["FleetForgeParallelEnv"]
