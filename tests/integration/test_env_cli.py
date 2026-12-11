"""T-ENV-1..4 and T-CLI-1..4."""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
from pettingzoo.test import parallel_api_test
from typer.testing import CliRunner

from fleetforge.cli import app
from fleetforge.envs import FleetForgeParallelEnv

RUNNER = CliRunner()


def env(**kwargs) -> FleetForgeParallelEnv:
    overrides = kwargs.pop("overrides", {"horizon": 120})
    return FleetForgeParallelEnv("nominal", overrides=overrides, **kwargs)


def test_parallel_api_test() -> None:
    """T-ENV-1: the official PettingZoo parallel test passes."""
    environment = env(overrides={"horizon": 200})
    parallel_api_test(environment, num_cycles=220)


def test_masks_and_infos_match_simulator() -> None:
    """T-ENV-2: info masks equal the simulator masks and validity is reported."""
    environment = env()
    _obs, infos = environment.reset()
    for agent in environment.agents:
        assert list(infos[agent]["action_mask"]) == [
            int(v) for v in environment._sim.masks()[agent]
        ]
    observations, _rewards, _terms, _truncs, infos = environment.step(
        {"amr_0": 1, "amr_1": 0, "claw_0": 0}
    )
    assert infos["amr_0"]["executed_action"] == 1
    assert infos["amr_0"]["action_valid"] is True
    assert observations["amr_0"].dtype == np.int32


def test_state_vector_and_spaces() -> None:
    """T-ENV-3: state() equals the privileged vector; shapes and dtypes match."""
    environment = env()
    state = environment.state()
    assert state.shape == (54,)
    assert state.dtype == np.int32
    assert list(state) == environment._sim.privileged_state()
    assert environment.observation_space("amr_0").shape == (34,)
    assert environment.observation_space("claw_0").shape == (28,)
    assert environment.action_space("amr_0").n == 7
    assert environment.action_space("claw_0").n == 3


def test_seeding_and_options() -> None:
    """T-ENV-4: same seed gives identical rollouts; options overrides apply."""
    actions = {"amr_0": 4, "amr_1": 3, "claw_0": 0}
    first = env()
    first.reset(seed=7)
    second = env()
    second.reset(seed=7)
    for _ in range(30):
        a = first.step(actions)
        b = second.step(actions)
        assert all(np.array_equal(a[0][agent], b[0][agent]) for agent in first.possible_agents)
    third = env()
    third.reset(seed=8)
    outputs = [third.step(actions)[0]["amr_0"].tolist() for _ in range(30)]
    assert outputs[-1] != a[0]["amr_0"].tolist()

    overridden = env(overrides={"horizon": 120})
    overridden.reset(options={"scenario_overrides": {"observation_level": 0}})
    assert overridden._sim.scenario.observation_level == 0


def test_truncation_empties_agents() -> None:
    environment = env(overrides={"horizon": 100})
    environment.reset()
    for _ in range(100):
        _obs, _r, _t, truncs, _i = environment.step({"amr_0": 0, "amr_1": 0, "claw_0": 0})
    assert truncs["amr_0"] is True
    assert environment.agents == []
    assert environment.step({}) == ({}, {}, {}, {}, {})


def test_cli_scenarios_and_run(tmp_path: Path) -> None:
    """T-CLI-1: commands exit 0 and print the expected markers."""
    result = RUNNER.invoke(app, ["scenarios"])
    assert result.exit_code == 0, result.stdout
    assert "nominal" in result.stdout and result.stdout.rstrip().endswith("OK")
    result = RUNNER.invoke(
        app,
        ["run", "--scenario", "nominal", "--horizon", "110", "--out", str(tmp_path)],
    )
    assert result.exit_code == 0, result.stdout
    assert "delivered" in result.stdout and result.stdout.rstrip().endswith("OK")
    folders = [path for path in tmp_path.iterdir() if path.is_dir()]
    assert len(folders) == 1


def test_cli_error_exit_codes(tmp_path: Path) -> None:
    """T-CLI-2: usage and scenario errors exit 2; validation failure exits 1."""
    result = RUNNER.invoke(app, ["run", "--scenario", "does_not_exist"])
    assert result.exit_code == 2
    assert "FAIL" in result.stdout

    episode = RUNNER.invoke(
        app, ["run", "--scenario", "nominal", "--horizon", "100", "--out", str(tmp_path)]
    )
    assert episode.exit_code == 0
    folder = next(path for path in tmp_path.iterdir() if path.is_dir())
    (folder / "boxes.parquet").unlink()
    result = RUNNER.invoke(app, ["validate", str(folder)])
    assert result.exit_code == 1
    assert result.stdout.rstrip().endswith("FAIL: validation errors")


def test_cli_replay_export_and_demo(tmp_path: Path) -> None:
    """T-CLI-3/4: replay, CSV export and demo."""
    episode = RUNNER.invoke(
        app, ["run", "--scenario", "nominal", "--horizon", "100", "--out", str(tmp_path)]
    )
    assert episode.exit_code == 0
    folder = next(path for path in tmp_path.iterdir() if path.is_dir())
    result = RUNNER.invoke(app, ["replay", str(folder)])
    assert result.exit_code == 0, result.stdout
    out = tmp_path / "csv"
    result = RUNNER.invoke(app, ["export", str(folder), "--out", str(out)])
    assert result.exit_code == 0
    assert (out / "trajectory.csv").is_file()
    assert (out / "agent_steps.csv").is_file()

    demo_dir = tmp_path / "demo"
    os.environ["FLEETFORGE_RUNS_DIR"] = str(demo_dir)
    try:
        result = RUNNER.invoke(app, ["demo"])
    finally:
        os.environ.pop("FLEETFORGE_RUNS_DIR")
    assert result.exit_code == 0, result.stdout
    assert result.stdout.rstrip().endswith("OK")


def test_cli_counterfactual(tmp_path: Path) -> None:
    episode = RUNNER.invoke(
        app, ["run", "--scenario", "recovery_scripted", "--horizon", "480", "--out", str(tmp_path)]
    )
    assert episode.exit_code == 0, episode.stdout
    folder = next(path for path in tmp_path.iterdir() if path.is_dir())
    result = RUNNER.invoke(app, ["counterfactual", str(folder), "--all", "--mode", "recorded"])
    assert result.exit_code == 0, result.stdout
    labels = json.loads((folder / "labels.json").read_text("utf-8"))
    assert len(labels) == 4
