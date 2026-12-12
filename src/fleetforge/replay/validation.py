"""Episode validation: shallow checks plus the deep replay checks V14 and V15."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fleetforge.disruptions.schedule import generate_schedule
from fleetforge.errors import EpisodeError
from fleetforge.recording.reader import read_episode
from fleetforge.recording.validators import validate_shallow
from fleetforge.replay.exact import episode_scenario, replay_exact
from fleetforge.scenario.layouts import layout_for


def validate_episode(path: Path | str, deep: bool = False) -> dict[str, Any]:
    """Run V1 to V13, and with ``deep`` also V14 and V15."""
    report = validate_shallow(path)
    if not deep:
        return report
    errors: list[dict[str, Any]] = list(report["errors"])
    errors.extend(_v14(path))
    errors.extend(_v15(path))
    checks = [check for check in report["checks"] if check["id"] not in ("V14", "V15")]
    failed = {error["id"] for error in errors}
    for check_id in ("V14", "V15"):
        checks.append(
            {
                "id": check_id,
                "level": "deep",
                "ok": check_id not in failed,
                "failures": [
                    (e["id"], e["table"], e["row"], e["reason"])
                    for e in errors
                    if e["id"] == check_id
                ],
            }
        )
    report["checks"] = checks
    report["errors"] = errors
    report["ok"] = not errors
    report["level"] = "deep"
    return report


def _v14(path: Path | str) -> list[dict[str, Any]]:
    result = replay_exact(path)
    if result.ok:
        return []
    return [
        {
            "id": "V14",
            "table": "trajectory.parquet",
            "row": result.first_mismatch_tick or -1,
            "reason": f"replay diverged at tick {result.first_mismatch_tick} ({result.field})",
        }
    ]


def _v15(path: Path | str) -> list[dict[str, Any]]:
    try:
        episode = read_episode(path)
        scenario = episode_scenario(path)
    except EpisodeError as exc:
        return [{"id": "V15", "table": "scenario.yaml", "row": -1, "reason": str(exc)}]
    space = layout_for(scenario.layout).target_space()
    regenerated = [
        event for event in generate_schedule(scenario) if event.source in ("generator", "scripted")
    ]
    recorded = [row for row in episode.events if row["source"] in ("generator", "scripted")]
    if len(regenerated) != len(recorded):
        return [
            {
                "id": "V15",
                "table": "events.parquet",
                "row": -1,
                "reason": f"regenerated {len(regenerated)} events, recorded {len(recorded)}",
            }
        ]
    problems = []
    for expected, row in zip(regenerated, recorded, strict=True):
        actual = (
            int(row["event_id"]),
            row["type"],
            row["target"],
            int(row["onset"]),
            int(row["end"]),
            int(row["severity"]),
            row["source"],
        )
        wanted = (
            expected.event_id,
            expected.type_name,
            expected.target_name(space),
            expected.onset,
            expected.end,
            expected.severity,
            expected.source,
        )
        if actual != wanted:
            problems.append(
                {
                    "id": "V15",
                    "table": "events.parquet",
                    "row": int(row["event_id"]),
                    "reason": f"regenerated {wanted} but recorded {actual}",
                }
            )
            break
    return problems


__all__ = ["validate_episode"]
