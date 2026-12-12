"""Black-box agent: every ``fleetforge`` console command, as a user runs it."""

from __future__ import annotations

import csv
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import Case, run_agent, run_cli  # noqa: E402

# The scripted preset fires its last fault at tick 450, so every recording it
# produces must run past that tick (scenario validation rejects shorter ones).
HORIZON = 480
LAST_FAULT_TICK = 450


def record() -> Path:
    folder = Path(tempfile.mkdtemp(prefix="ff-cli-"))
    result = run_cli(
        ["run", "--scenario", "recovery_scripted", "--horizon", str(HORIZON), "--out", str(folder)]
    )
    assert result.returncode == 0, result.stdout + result.stderr
    episodes = [path for path in folder.iterdir() if path.is_dir()]
    assert len(episodes) == 1, [path.name for path in folder.iterdir()]
    return episodes[0]


def first_event(episode: Path) -> int:
    from fleetforge.recording import read_episode

    events = read_episode(episode).events
    assert events, "scripted scenario recorded no events"
    return int(events[0]["event_id"])


def test_scenarios() -> None:
    result = run_cli(["scenarios"])
    assert result.returncode == 0, result.stderr
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert lines[-1].strip() == "OK", lines[-3:]
    names = [line.split()[0] for line in lines[:-1]]
    assert len(names) == 10, names
    assert "nominal" in names and "recovery_scripted" in names


def test_run_without_recording() -> None:
    result = run_cli(["run", "--scenario", "nominal", "--horizon", "100", "--no-record"])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ticks 100" in result.stdout, result.stdout
    assert result.stdout.strip().endswith("OK")


def test_run_records_an_episode() -> None:
    episode = record()
    for name in ("manifest.json", "summary.json", "validation.json", "scenario.yaml"):
        assert (episode / name).is_file(), name
    assert (episode / "trajectory.parquet").is_file()


def test_validate_passes() -> None:
    episode = record()
    result = run_cli(["validate", str(episode)])
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip().endswith("OK"), result.stdout


def test_replay_matches() -> None:
    episode = record()
    result = run_cli(["replay", str(episode)])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "replay matched" in result.stdout, result.stdout


def test_demo_end_to_end() -> None:
    result = run_cli(["demo"], timeout=420)
    assert result.returncode == 0, result.stdout[-800:] + result.stderr[-800:]
    assert "deep validation ok" in result.stdout, result.stdout[-500:]
    assert result.stdout.strip().endswith("OK")


def test_unknown_scenario_exits_two() -> None:
    result = run_cli(["run", "--scenario", "not_a_scenario", "--horizon", "100", "--no-record"])
    assert result.returncode == 2, result.returncode
    assert "FAIL" in result.stdout, result.stdout


def test_native_backend_is_refused_cleanly() -> None:
    result = run_cli(
        ["run", "--scenario", "nominal", "--horizon", "100", "--no-record", "--backend", "native"]
    )
    assert result.returncode == 2, (result.returncode, result.stdout)
    assert "FAIL" in result.stdout and "native" in result.stdout.lower(), result.stdout


def test_counterfactual_all_writes_labels() -> None:
    episode = record()
    result = run_cli(["counterfactual", str(episode), "--all"], timeout=600)
    assert result.returncode == 0, result.stdout[-600:] + result.stderr[-600:]
    assert "wrote labels for 4 events" in result.stdout, result.stdout
    assert (episode / "labels.json").is_file()


def test_counterfactual_single_and_modes() -> None:
    episode = record()
    event_id = first_event(episode)
    recorded = run_cli(["counterfactual", str(episode), "--remove", str(event_id)])
    assert recorded.returncode == 0, recorded.stdout[-600:] + recorded.stderr[-600:]
    assert "divergence" in recorded.stdout, recorded.stdout
    controller = run_cli(
        ["counterfactual", str(episode), "--remove", str(event_id), "--mode", "controller:fixed_roles"]
    )
    assert controller.returncode == 0, controller.stdout[-600:]
    assert "stage" in controller.stdout and "OK" in controller.stdout


def test_export_csv() -> None:
    episode = record()
    out = Path(tempfile.mkdtemp(prefix="ff-csv-"))
    result = run_cli(["export", str(episode), "--format", "csv", "--out", str(out)])
    assert result.returncode == 0, result.stdout + result.stderr
    target = out / "trajectory.csv"
    assert target.is_file(), sorted(path.name for path in out.iterdir())
    rows = list(csv.DictReader(target.open(encoding="utf-8")))
    assert len(rows) == HORIZON + 1, len(rows)
    assert rows[0]["tick"] == "0" and rows[-1]["tick"] == str(HORIZON)


def test_bench() -> None:
    result = run_cli(["bench", "--ticks", "200"], timeout=300)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "backend py" in result.stdout, result.stdout
    assert "ticks/s" in result.stdout
    assert result.stdout.strip().endswith("OK")


def test_help_lists_commands() -> None:
    result = run_cli(["--help"])
    assert result.returncode == 0, result.stderr
    for command in ("run", "validate", "replay", "counterfactual", "export", "bench", "serve", "demo"):
        assert command in result.stdout, command


def test_unknown_controller_fails() -> None:
    result = run_cli(
        ["run", "--scenario", "nominal", "--horizon", "100", "--no-record",
         "--controllers", "amr_0=not_a_controller"]
    )
    assert result.returncode != 0, "a made-up controller was accepted"
    assert "FAIL" in result.stdout, result.stdout


def test_every_preset_runs_headless() -> None:
    listing = run_cli(["scenarios"])
    names = [
        line.split()[0]
        for line in listing.stdout.splitlines()
        if line.strip() and line.strip() != "OK"
    ]
    assert len(names) == 10, names
    for name in names:
        horizon = HORIZON if name == "recovery_scripted" else 100
        result = run_cli(["run", "--scenario", name, "--horizon", str(horizon), "--no-record"])
        assert result.returncode == 0, (name, result.stdout[-300:], result.stderr[-300:])
        assert result.stdout.strip().endswith("OK"), (name, result.stdout[-200:])


CASES = [
    Case("cli-01", "cli", "scenarios lists ten presets", test_scenarios),
    Case("cli-02", "cli", "run --no-record finishes", test_run_without_recording),
    Case("cli-03", "recording", "run writes a complete episode", test_run_records_an_episode),
    Case("cli-04", "recording", "validate accepts a fresh episode", test_validate_passes),
    Case("cli-05", "replay", "replay matches every tick", test_replay_matches),
    Case("cli-06", "recording", "demo deep-validates", test_demo_end_to_end),
    Case("cli-07", "cli", "unknown scenario exits 2", test_unknown_scenario_exits_two),
    Case("cli-08", "native", "native backend is refused with a reason", test_native_backend_is_refused_cleanly),
    Case("cli-09", "replay", "counterfactual --all writes labels", test_counterfactual_all_writes_labels),
    Case("cli-10", "replay", "counterfactual single and controller mode", test_counterfactual_single_and_modes),
    Case("cli-11", "recording", "export writes readable CSV", test_export_csv),
    Case("cli-12", "cli", "bench reports ticks per second", test_bench),
    Case("cli-13", "cli", "help lists every command", test_help_lists_commands),
    Case("cli-14", "controllers", "unknown controller is rejected", test_unknown_controller_fails),
    Case("cli-15", "scenario", "all ten presets run headless", test_every_preset_runs_headless),
]

if __name__ == "__main__":
    sys.exit(run_agent("backend_cli", "CLI", CASES))
