"""Black-box agent: the PettingZoo parallel environment (docs/09 section 4)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import Case, run_agent  # noqa: E402

ACTIONS = {"amr_0": 4, "amr_1": 3, "claw_0": 0}
NOOP = {"amr_0": 0, "amr_1": 0, "claw_0": 0}


def env(**kwargs: object):
    from fleetforge.envs import FleetForgeParallelEnv

    overrides = kwargs.pop("overrides", {"horizon": 120})
    return FleetForgeParallelEnv("nominal", overrides=overrides, **kwargs)


def test_parallel_api() -> None:
    from pettingzoo.test import parallel_api_test

    parallel_api_test(env(overrides={"horizon": 160}), num_cycles=180)


def test_spaces() -> None:
    environment = env()
    assert environment.possible_agents == ["amr_0", "amr_1", "claw_0"]
    assert environment.observation_space("amr_0").shape == (34,)
    assert environment.observation_space("claw_0").shape == (28,)
    assert int(environment.observation_space("amr_0").low[0]) == -1
    assert int(environment.observation_space("amr_0").high[0]) == 1_000_000
    assert environment.action_space("amr_0").n == 7
    assert environment.action_space("claw_0").n == 3
    observations, _ = environment.reset()
    for agent, vector in observations.items():
        assert vector.dtype == np.int32, (agent, vector.dtype)
        assert vector.shape == environment.observation_space(agent).shape


def test_masks_and_infos() -> None:
    environment = env()
    _observations, infos = environment.reset()
    assert sorted(infos) == ["amr_0", "amr_1", "claw_0"]
    for agent, info in infos.items():
        mask = info["action_mask"]
        assert mask.dtype == np.int8, (agent, mask.dtype)
        assert len(mask) == environment.action_space(agent).n
        assert int(mask[0]) == 1
    observations, rewards, terms, truncs, infos = environment.step(ACTIONS)
    assert infos["amr_0"]["executed_action"] in range(7)
    assert isinstance(infos["amr_0"]["action_valid"], bool)
    assert list(infos["amr_0"]["reward_components"])
    assert terms["amr_0"] is False
    assert truncs["amr_0"] is False
    assert set(rewards) == set(observations) == set(ACTIONS)


def test_rewards_are_milli_rewards() -> None:
    environment = env()
    environment.reset()
    for _ in range(60):
        _obs, rewards, _t, _tr, infos = environment.step(ACTIONS)
        for agent, value in rewards.items():
            components = infos[agent]["reward_components"]
            assert abs(int(round(value * 1000)) - sum(components)) <= 1, (
                agent,
                value,
                components,
            )


def test_truncation() -> None:
    environment = env(overrides={"horizon": 100})
    environment.reset()
    last = None
    for _ in range(100):
        last = environment.step(NOOP)
    assert last is not None
    truncs = last[3]
    assert all(truncs[agent] is True for agent in ("amr_0", "amr_1", "claw_0")), truncs
    assert environment.agents == []
    assert environment.step({}) == ({}, {}, {}, {}, {})


def test_state_vector() -> None:
    environment = env()
    environment.reset()
    state = environment.state()
    assert state.dtype == np.int32
    assert state.shape == environment.state_space.shape, (
        state.shape,
        environment.state_space.shape,
    )
    assert state.shape == (54,)
    assert int(state[0]) == 0
    environment.step(ACTIONS)
    assert int(environment.state()[0]) == 1


def test_seeding_is_reproducible() -> None:
    first, second = env(), env()
    first.reset(seed=7)
    second.reset(seed=7)
    for _ in range(40):
        left = first.step(ACTIONS)
        right = second.step(ACTIONS)
        for agent in first.possible_agents:
            assert np.array_equal(left[0][agent], right[0][agent]), agent
    third = env()
    third.reset(seed=8)
    for _ in range(40):
        other = third.step(ACTIONS)
    assert not np.array_equal(other[0]["amr_0"], left[0]["amr_0"]), "different seed, same rollout"


def test_scenario_overrides_through_reset() -> None:
    environment = env(overrides={"horizon": 120})
    environment.reset(options={"scenario_overrides": {"observation_level": 0, "horizon": 100}})
    last = None
    for _ in range(100):
        last = environment.step(NOOP)
    assert last is not None and last[3]["amr_0"] is True
    assert environment.agents == []


CASES = [
    Case("env-01", "env", "official parallel API test passes", test_parallel_api),
    Case("env-02", "env", "spaces match the spec", test_spaces),
    Case("env-03", "env", "infos carry masks and validity", test_masks_and_infos),
    Case("env-04", "env", "rewards are milli-rewards", test_rewards_are_milli_rewards),
    Case("env-05", "env", "truncation empties the agents", test_truncation),
    Case("env-06", "env", "the state vector is exposed", test_state_vector),
    Case("env-07", "env", "seeded rollouts match", test_seeding_is_reproducible),
    Case("env-08", "env", "reset options override the scenario", test_scenario_overrides_through_reset),
]

if __name__ == "__main__":
    sys.exit(run_agent("backend_env", "PettingZoo environment", CASES))
