"""Black-box agent: recording artifacts, validators, replay and tampering."""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import (  # noqa: E402
    Case,
    parquet_column,
    run_agent,
    run_cli,
    tamper_parquet,
)

# recovery_scripted fires its last fault at tick 450; a shorter run is invalid.
HORIZON = 480
TABLES = ("trajectory", "agent_steps", "events", "boxes")


def record() -> Path:
    folder = Path(tempfile.mkdtemp(prefix="ff-rec-"))
    result = run_cli(
        ["run", "--scenario", "recovery_scripted", "--horizon", str(HORIZON),
         "--seed", "11", "--out", str(folder)]
    )
    assert result.returncode == 0, result.stdout[-600:] + result.stderr[-600:]
    episodes = [path for path in folder.iterdir() if path.is_dir()]
    assert len(episodes) == 1, [path.name for path in folder.iterdir()]
    return episodes[0]


def episode_of(path: Path):
    from fleetforge.recording import read_episode

    return read_episode(path)


def test_artifacts_and_versions() -> None:
    folder = record()
    for name in ("manifest.json", "summary.json", "validation.json", "scenario.yaml",
                 "layout.json", "trajectory.parquet", "agent_steps.parquet",
                 "events.parquet", "boxes.parquet"):
        assert (folder / name).is_file(), name
    episode = episode_of(folder)
    for key in ("schema_version", "simulator_version", "catalogue_version", "episode_id", "ticks"):
        assert key in episode.manifest, (key, sorted(episode.manifest))
    assert episode.manifest["schema_version"] == 1
    assert episode.summary["ticks"] == HORIZON
    assert set(episode.tables) >= {"trajectory.parquet", "agent_steps.parquet"}


def test_validation_report() -> None:
    folder = record()
    episode = episode_of(folder)
    assert episode.validation["ok"] is True, episode.validation
    assert episode.validation["errors"] == [], episode.validation["errors"][:3]
    result = run_cli(["validate", str(folder), "--deep"])
    assert result.returncode == 0, result.stdout
    assert result.stdout.strip().endswith("OK")


def test_replay_counts_ticks() -> None:
    folder = record()
    from fleetforge.replay import replay_exact

    replay = replay_exact(folder)
    assert replay.ok is True, replay.as_dict()
    assert replay.ticks_compared >= HORIZON, replay.ticks_compared
    result = run_cli(["replay", str(folder)])
    assert result.returncode == 0, result.stdout
    assert "replay matched" in result.stdout, result.stdout


def test_trajectory_is_complete() -> None:
    folder = record()
    ticks = parquet_column(folder, "trajectory", "tick")
    states = parquet_column(folder, "trajectory", "state")
    assert ticks == list(range(HORIZON + 1)), (len(ticks), ticks[:3], ticks[-3:])
    assert all(len(state) == 54 for state in states)
    agents = set(parquet_column(folder, "agent_steps", "agent"))
    assert agents == {"amr_0", "amr_1", "claw_0"}, agents
    actions = set(parquet_column(folder, "agent_steps", "action"))
    assert 99 not in actions
    assert episode_of(folder).boxes, "no boxes were recorded"


def test_determinism_across_runs() -> None:
    left, right = record(), record()
    assert parquet_column(left, "trajectory", "state") == parquet_column(
        right, "trajectory", "state"
    ), "same seed, different trajectory"
    assert parquet_column(left, "agent_steps", "reward") == parquet_column(
        right, "agent_steps", "reward"
    )
    assert episode_of(left).summary["counters"] == episode_of(right).summary["counters"]


def test_validate_catches_a_bad_action() -> None:
    source = record()
    folder = source.parent / (source.name + "-bad")
    shutil.copytree(source, folder)
    tamper_parquet(folder, "agent_steps", "action", 0, 99)
    from fleetforge.replay import validate_episode

    report = validate_episode(folder, deep=True)
    assert report["ok"] is False, "an out-of-range action passed validation"
    assert any("action" in error["reason"] for error in report["errors"]), report["errors"][:3]
    result = run_cli(["validate", str(folder)])
    assert result.returncode != 0, result.returncode
    assert "FAIL" in result.stdout


def test_replay_catches_a_tampered_state() -> None:
    source = record()
    folder = source.parent / (source.name + "-tampered")
    shutil.copytree(source, folder)
    hashes = parquet_column(folder, "trajectory", "state_hash")
    assert len(hashes[12]) == 64, hashes[12]
    tamper_parquet(folder, "trajectory", "state_hash", 12, "0" * 64)
    from fleetforge.replay import replay_exact

    replay = replay_exact(folder)
    assert replay.ok is False, "replay accepted a state that never happened"
    assert replay.first_mismatch_tick == 12, replay.first_mismatch_tick
    result = run_cli(["replay", str(folder)])
    assert result.returncode == 1, result.returncode
    assert "mismatch" in result.stdout, result.stdout


def test_counterfactual_labels() -> None:
    folder = record()
    event_id = int(episode_of(folder).events[0]["event_id"])
    from fleetforge.replay import replay_counterfactual

    result = replay_counterfactual(folder, event_id, "recorded")
    assert result.event_id == event_id
    assert isinstance(result.first_divergence_tick, int)
    assert len(result.labels["stage_deficit"]) >= 1
    assert set(result.deltas) >= {"delta_delivered", "delta_rejected", "delta_dropped"}
    labels = folder / "labels.json"
    output = run_cli(["counterfactual", str(folder), "--all"], timeout=600)
    assert output.returncode == 0, output.stdout[-500:]
    assert labels.is_file()
    assert "stage_deficit" in labels.read_text(encoding="utf-8")


def test_table_columns() -> None:
    folder = record()
    episode = episode_of(folder)
    expected = {
        "trajectory.parquet": ["tick", "state", "active_events"],
        "agent_steps.parquet": ["tick", "agent", "action", "action_executed", "reward"],
    }
    for name, columns in expected.items():
        table = episode.tables.get(name)
        assert table is not None, name
        assert set(columns) <= set(table.schema.names), (name, sorted(table.schema.names))
    assert {"event_id", "type", "target", "onset", "duration"} <= set(episode.events[0])


def test_no_record_writes_nothing() -> None:
    folder = Path(tempfile.mkdtemp(prefix="ff-norecord-"))
    result = run_cli(
        ["run", "--scenario", "nominal", "--horizon", "100", "--no-record", "--out", str(folder)]
    )
    assert result.returncode == 0, result.stdout
    assert list(folder.iterdir()) == [], [path.name for path in folder.iterdir()]


def test_export_tables() -> None:
    folder = record()
    out = Path(tempfile.mkdtemp(prefix="ff-export-"))
    result = run_cli(["export", str(folder), "--format", "csv", "--out", str(out)])
    assert result.returncode == 0, result.stdout
    assert "exported" in result.stdout
    for name in TABLES:
        assert (out / f"{name}.csv").is_file(), name


CASES = [
    Case("rec-01", "recording", "artifacts and version stamps", test_artifacts_and_versions),
    Case("rec-02", "recording", "validation report and deep check", test_validation_report),
    Case("rec-03", "replay", "replay compares every tick", test_replay_counts_ticks),
    Case("rec-04", "recording", "trajectory and agents are complete", test_trajectory_is_complete),
    Case("rec-05", "recording", "same seed reproduces the episode", test_determinism_across_runs),
    Case("rec-06", "recording", "validator rejects a bad action", test_validate_catches_a_bad_action),
    Case("rec-07", "replay", "replay rejects a tampered state", test_replay_catches_a_tampered_state),
    Case("rec-08", "replay", "counterfactual writes labels", test_counterfactual_labels),
    Case("rec-09", "recording", "export writes every table", test_export_tables),
    Case("rec-10", "recording", "episode tables keep their columns", test_table_columns),
    Case("rec-11", "recording", "--no-record writes no folder", test_no_record_writes_nothing),
]

if __name__ == "__main__":
    sys.exit(run_agent("backend_record", "Recording and replay", CASES))
