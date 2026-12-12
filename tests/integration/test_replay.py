"""T-RPL-1..7: exact replay, counterfactuals, labels and V14/V15."""

from __future__ import annotations

from pathlib import Path

import pytest

from fleetforge.catalogue.targets import TargetSpace
from fleetforge.disruptions.labels import compute_labels
from fleetforge.recording import Recorder, read_episode
from fleetforge.replay import labels_for_all, replay_counterfactual, replay_exact, validate_episode
from fleetforge.runner import run_episode
from fleetforge.scenario import load_scenario
from fleetforge.world.events import Event


def record(tmp_path: Path, preset: str = "recovery_scripted", **overrides):
    scenario = load_scenario(preset, {"horizon": 480, **overrides})
    recorder = Recorder(runs_dir=tmp_path)
    return run_episode(scenario, "fixed_roles", recorder=recorder)


def test_exact_replay_matches(tmp_path: Path) -> None:
    """T-RPL-1: every hash and observation reproduces."""
    result = record(tmp_path, "compound_conveyor_claw")
    replay = replay_exact(result.path)
    assert replay.ok, replay.as_dict()
    assert replay.ticks_compared == 480


def test_exact_replay_with_human_event(tmp_path: Path) -> None:
    """T-RPL-2: a human-injected episode replays exactly."""
    from fleetforge.controllers.registry import make_controllers
    from fleetforge.sim import Simulator

    scenario = load_scenario("nominal", {"horizon": 120})
    simulator = Simulator(scenario)
    recorder = Recorder(runs_dir=tmp_path)
    recorder.begin(scenario, simulator, dict.fromkeys(("amr_0", "amr_1", "claw_0"), "fixed_roles"))
    controllers = make_controllers(("amr_0", "amr_1", "claw_0"), "fixed_roles", 3)
    simulator.inject_event("belt_slowdown", "belt_a", 10, 500)
    recorder.observe_state(simulator)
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
    assert replay_exact(path).ok


def test_counterfactual_matches_until_onset(tmp_path: Path) -> None:
    """T-RPL-3: counterfactual equals the original up to the removed event's onset."""
    result = record(tmp_path)
    episode = read_episode(result.path)
    event_id = int(episode.events[0]["event_id"])
    onset = int(episode.events[0]["onset"])
    counterfactual = replay_counterfactual(result.path, event_id, "recorded")
    assert counterfactual.first_divergence_tick is not None
    assert counterfactual.first_divergence_tick >= onset


def test_scripted_jam_produces_deficit(tmp_path: Path) -> None:
    """T-RPL-4: a jam on a steadily fed belt costs a downstream stage and cascades."""
    scenario = load_scenario(
        "nominal",
        {
            "horizon": 400,
            "arrival_permille": 400,
            "disruptions": {
                "scripted": [{"type": "belt_jam", "target": "belt_b", "onset": 100, "duration": 60}]
            },
        },
    )
    recorder = Recorder(runs_dir=tmp_path)
    result = run_episode(scenario, "fixed_roles", recorder=recorder)
    counterfactual = replay_counterfactual(result.path, 0, "controller:fixed_roles")
    labels = counterfactual.labels
    assert max(labels["stage_deficit"]) >= 1, labels
    assert labels["cascade_depth"] >= 1, labels
    assert labels["time_to_first_symptom"] >= 0, labels


def test_sensor_removal_keeps_state_series(tmp_path: Path) -> None:
    """T-RPL-5: removing a sensor dropout leaves the physical state series identical."""
    result = record(tmp_path)
    episode = read_episode(result.path)
    sensor = [row for row in episode.events if row["type"] == "sensor_dropout"][0]
    counterfactual = replay_counterfactual(result.path, int(sensor["event_id"]), "recorded")
    assert counterfactual.first_divergence_tick is None
    assert counterfactual.labels["affected_stages"] == []
    assert counterfactual.labels["cascade_depth"] == -1


def test_label_formulas() -> None:
    """T-RPL-6: synthetic exit series give the documented label values."""
    full = [[0, 1, 2, 3], [0, 1, 2, 3], [0, 0, 1, 2], [0, 0, 1, 2]]
    counter = [[0, 1, 2, 3], [0, 1, 2, 3], [0, 0, 2, 3], [0, 0, 2, 3]]
    event = Event(event_id=0, type=2, target=2, onset=1, end=2, severity=500)
    labels = compute_labels(full, counter, event, 10, TargetSpace())
    assert labels["stage_deficit"] == [0, 0, 1, 1]
    assert labels["stage_latency"] == [-1, -1, 1, 1]
    assert labels["affected_stages"] == [2, 3]
    assert labels["cascade_depth"] == 1
    assert labels["time_to_first_symptom"] == 1

    sensor = Event(event_id=1, type=6, target=6, onset=1, end=2, severity=1000, agents=7)
    none = compute_labels(full, full, sensor, 10, TargetSpace())
    assert none["affected_stages"] == []
    assert none["cascade_depth"] == -1
    assert none["time_to_first_symptom"] == -1


def test_deep_validation_passes_and_v15_catches_edits(tmp_path: Path) -> None:
    """T-RPL-7: V14 and V15 pass on a clean episode and fail on an altered event row."""
    result = record(tmp_path)
    report = validate_episode(result.path, deep=True)
    assert report["ok"], report["errors"]
    import pyarrow.parquet as pq

    path = result.path / "events.parquet"
    table = pq.read_table(path)
    rows = table.to_pylist()
    rows[0]["severity"] = int(rows[0]["severity"]) + 1
    pq.write_table(table.__class__.from_pylist(rows, schema=table.schema), path)
    broken = validate_episode(result.path, deep=True)
    assert not broken["ok"]
    assert "V15" in {error["id"] for error in broken["errors"]}


@pytest.mark.slow
def test_all_controllers_and_presets_replay(tmp_path: Path) -> None:
    """T-RPL-1 (full): every preset with several controllers replays exactly."""
    for preset in ("nominal", "single_conveyor", "compound_amr_demand", "shifted_severe"):
        for controller in ("fixed_roles", "greedy_nearest", "recovery_aware", "random_valid"):
            scenario = load_scenario(preset, {"horizon": 120})
            recorder = Recorder(runs_dir=tmp_path / f"{preset}-{controller}")
            result = run_episode(scenario, controller, recorder=recorder)
            assert replay_exact(result.path).ok, (preset, controller)


def test_labels_for_all_writes_file(tmp_path: Path) -> None:
    result = record(tmp_path)
    rows = labels_for_all(result.path, "recorded")
    assert len(rows) == len(read_episode(result.path).events)
    assert (result.path / "labels.json").is_file()
    assert all("stage_deficit" in row for row in rows)
