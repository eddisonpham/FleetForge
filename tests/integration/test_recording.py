"""T-REC-1..5 and T-VAL-1: recording, reading, summaries and clean validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fleetforge.recording import Recorder, read_episode, validate_shallow
from fleetforge.recording.schema import REQUIRED_FILES
from fleetforge.runner import run_episode
from fleetforge.scenario import load_scenario


def record(tmp_path: Path, preset: str = "nominal", ticks: int = 120, **overrides):
    scenario = load_scenario(preset, {"horizon": max(ticks, 100), **overrides})
    recorder = Recorder(runs_dir=tmp_path)
    return run_episode(scenario, "fixed_roles", recorder=recorder), recorder


def test_folder_contents_and_shapes(tmp_path: Path) -> None:
    """T-REC-1: exact files, columns, row counts."""
    result, recorder = record(tmp_path)
    path = result.path
    assert path is not None and path.is_dir()
    for name in REQUIRED_FILES:
        assert (path / name).is_file(), name
    episode = read_episode(path)
    ticks = int(episode.manifest["ticks"])
    assert len(episode.trajectory) == ticks + 1
    assert len(episode.agent_steps) == 3 * ticks
    # Every admission and every combination adds one box row (D-044).
    counters = episode.summary["counters"]
    assert len(episode.boxes) == int(counters["admitted"]) + int(counters["combined"])
    assert list(episode.tables["trajectory.parquet"].schema.names) == [
        "tick",
        "state_hash",
        "state",
        "active_events",
    ]
    assert len(episode.trajectory[0]["state"]) == 59
    assert episode.manifest["scenario_name"] == "nominal"
    assert episode.manifest["chain_digest"] == result.chain_digest
    assert episode.summary["counters"]["delivered"] >= 1


def test_round_trip_every_preset(tmp_path: Path) -> None:
    """T-REC-2: read_episode returns what was recorded, for every preset."""
    from fleetforge.scenario.presets import preset_paths

    for name in sorted(preset_paths()):
        scenario = load_scenario(name, {"horizon": 480})
        recorder = Recorder(runs_dir=tmp_path / name)
        result = run_episode(scenario, "fixed_roles", recorder=recorder)
        episode = read_episode(result.path)
        assert int(episode.manifest["horizon"]) == 480
        assert len(episode.trajectory) == int(episode.manifest["ticks"]) + 1
        assert episode.summary["ticks"] == int(episode.manifest["ticks"])


def test_summary_agrees_with_tables(tmp_path: Path) -> None:
    """T-REC-3: independent recomputation matches the summary."""
    from fleetforge.recording.summary import build_summary

    _result, _recorder = record(tmp_path)
    episode = read_episode(_result.path)
    rebuilt = build_summary(
        episode.trajectory,
        episode.agent_steps,
        episode.events,
        episode.boxes,
        episode.summary["chain_digest"],
    )
    assert rebuilt == episode.summary


def test_human_actions_are_tagged(tmp_path: Path) -> None:
    """T-REC-4: human controller rows and human events carry the right tags."""
    from fleetforge.sim import Simulator

    scenario = load_scenario("nominal", {"horizon": 110})
    simulator = Simulator(scenario)
    simulator.reset()
    recorder = Recorder(runs_dir=tmp_path)
    recorder.begin(
        scenario, simulator, {"amr_0": "human", "amr_1": "fixed_roles", "claw_0": "fixed_roles"}
    )
    from fleetforge.controllers.registry import make_controllers

    simulator.inject_event("belt_jam", "belt_a", 10)
    recorder.observe_state(simulator)
    controllers = make_controllers(
        ("amr_0", "amr_1", "claw_0"),
        {"amr_0": "idle", "amr_1": "fixed_roles", "claw_0": "fixed_roles"},
    )
    while simulator.tick < scenario.horizon:
        observations = simulator.observations()
        masks = simulator.masks()
        actions = {
            agent: controllers[agent].act(observations[agent], masks[agent], simulator.tick)
            for agent in ("amr_0", "amr_1", "claw_0")
        }
        result = simulator.step(actions)
        recorder.record_step(simulator, observations, masks, actions, result)
    path = recorder.finish(simulator)
    episode = read_episode(path)
    rows = [row for row in episode.agent_steps if row["agent"] == "amr_0"]
    assert rows[0]["action_source"] == "human"
    assert rows[0]["controller_id"] == "human"
    assert episode.manifest["human_involved"] is True
    assert any(row["source"] == "human" for row in episode.events)


def test_episode_id_is_content_addressed(tmp_path: Path) -> None:
    """T-REC-5: same run, same id and identical files apart from created_utc."""
    first, _ = record(tmp_path / "a", ticks=110)
    second, _ = record(tmp_path / "b", ticks=110)
    assert first.episode_id == second.episode_id
    left = json.loads((first.path / "manifest.json").read_text("utf-8"))
    right = json.loads((second.path / "manifest.json").read_text("utf-8"))
    left.pop("created_utc")
    right.pop("created_utc")
    assert left == right
    for name in ("trajectory.parquet", "agent_steps.parquet", "events.parquet", "boxes.parquet"):
        assert (first.path / name).read_bytes() == (second.path / name).read_bytes()


def test_clean_episodes_validate(tmp_path: Path) -> None:
    """T-VAL-1: V1 to V13 pass on a clean episode."""
    result, _ = record(tmp_path, ticks=120)
    report = validate_shallow(result.path)
    assert report["ok"], report["errors"]
    assert [check["id"] for check in report["checks"]] == [
        "V1",
        "V2",
        "V3",
        "V4",
        "V5",
        "V6",
        "V7",
        "V8",
        "V9",
        "V10",
        "V11",
        "V12",
        "V13",
    ]


@pytest.mark.parametrize(
    ("label", "mutate", "expected"),
    [
        ("missing file", lambda p: (p / "boxes.parquet").unlink(), "V1"),
        (
            "short vector",
            lambda p: _edit_trajectory_state(p),
            "V4",
        ),
    ],
)
def test_planted_corruptions(tmp_path: Path, label: str, mutate, expected: str) -> None:
    """T-VAL-2 (subset): a planted corruption is caught by the expected id."""
    result, _ = record(tmp_path, ticks=110)
    mutate(result.path)
    report = validate_shallow(result.path)
    assert not report["ok"]
    assert expected in {error["id"] for error in report["errors"]}, report["errors"]


def _edit_trajectory_state(path: Path) -> None:
    import pyarrow.parquet as pq

    table = pq.read_table(path / "trajectory.parquet")
    rows = table.to_pylist()
    rows[0]["state"] = rows[0]["state"][:50]
    pq.write_table(
        table.__class__.from_pylist(rows, schema=table.schema), path / "trajectory.parquet"
    )


def test_incomplete_episode_is_rebuilt_not_reused(tmp_path: Path) -> None:
    """A stale episode folder without layout.json is reported, then rebuilt on re-record."""
    result, _recorder = record(tmp_path)
    path = result.path
    (path / "layout.json").unlink()
    report = validate_shallow(path)
    assert not report["ok"]
    assert any("layout.json" in failure["reason"] for failure in report["errors"])

    _result, _recorder = record(tmp_path)
    assert (path / "layout.json").is_file()
    assert read_episode(path).layout is not None


def test_recorder_reuses_the_runner_state_hash(tmp_path: Path) -> None:
    """The runner hands its per-tick hash to the recorder, so each tick is hashed once."""
    result, recorder = record(tmp_path)
    hashes = [row["state_hash"] for tick, row in sorted(recorder.state_rows.items())]
    assert len(hashes) == result.ticks + 1
    assert all(isinstance(value, str) and len(value) == 64 for value in hashes)
    assert len(set(hashes)) > 1
    assert result.chain_digest


def test_benchmark_recording_skips_shallow_validation(tmp_path: Path) -> None:
    """Skipping the write-time pass speeds benchmarks up without producing a bad episode."""
    scenario = load_scenario("nominal", {"horizon": 120})
    recorder = Recorder(runs_dir=tmp_path, validate=False)
    result = run_episode(scenario, "fixed_roles", recorder=recorder)
    assert result.path is not None
    written = json.loads((result.path / "validation.json").read_text("utf-8"))
    assert written["level"] == "skipped"
    assert validate_shallow(result.path)["ok"]
