"""Shallow validators V1 to V13 (docs/07 section 6)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fleetforge.catalogue.entities import COUNTER_NAMES, EVENT_TYPE_NAMES
from fleetforge.catalogue.targets import UnknownTarget
from fleetforge.recording.reader import read_episode
from fleetforge.recording.schema import MANIFEST_KEYS, TABLES
from fleetforge.recording.summary import build_summary
from fleetforge.scenario.layouts import DEFAULT_LAYOUT
from fleetforge.version import CATALOGUE_VERSION, SCHEMA_VERSION, SIMULATOR_VERSION
from fleetforge.world.canonical import chain_next, chain_start
from fleetforge.world.privileged import (
    BELT_BLOCK,
    BELTS_START,
    amr_count_of,
    amr_offset,
    belt_count_of,
    claw_count_of,
    claw_offset,
    vector_length,
)

CHECK_IDS = (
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
)


def validate_shallow(path: Path | str) -> dict[str, Any]:
    """Run V1 to V13 and return the report structure."""
    try:
        episode = read_episode(path)
    except Exception as exc:  # noqa: BLE001
        return _report([("V1", "folder", -1, f"cannot read episode: {exc}")], "shallow")
    if episode.layout is None:
        return _report(
            [("V1", "layout.json", -1, "episode has no layout.json; re-record it")],
            "shallow",
        )
    errors: list[tuple[str, str, int, str]] = []
    for check in (
        _v1,
        _v2,
        _v3,
        _v4,
        _v5,
        _v6,
        _v7,
        _v8,
        _v9,
        _v10,
        _v11,
        _v12,
        _v13,
    ):
        try:
            errors.extend(check(episode))
        except Exception as exc:  # noqa: BLE001
            errors.append((check.__name__.upper().replace("_V", "V"), "unknown", -1, str(exc)))
    return _report(errors, "shallow")


def _report(errors: list[tuple[str, str, int, str]], level: str) -> dict[str, Any]:
    checks = []
    failed = {error[0] for error in errors}
    for check_id in CHECK_IDS:
        checks.append(
            {
                "id": check_id,
                "level": "shallow",
                "ok": check_id not in failed,
                "failures": [e for e in errors if e[0] == check_id],
            }
        )
    return {
        "ok": not errors,
        "level": level,
        "checks": checks,
        "errors": [
            {"id": error[0], "table": error[1], "row": error[2], "reason": error[3]}
            for error in errors
        ],
    }


def _v1(episode: Any) -> list[tuple[str, str, int, str]]:
    problems = []
    for name in (
        "manifest.json",
        "scenario.yaml",
        "trajectory.parquet",
        "agent_steps.parquet",
        "events.parquet",
        "boxes.parquet",
        "summary.json",
    ):
        if not (episode.path / name).is_file():
            problems.append(("V1", name, -1, "required file missing"))
    manifest = episode.manifest
    for key in MANIFEST_KEYS:
        if key not in manifest:
            problems.append(("V1", "manifest.json", -1, f"missing key {key}"))
    if int(manifest.get("schema_version", -1)) != SCHEMA_VERSION:
        problems.append(("V1", "manifest.json", -1, "unsupported schema_version"))
    if manifest.get("simulator_version") != SIMULATOR_VERSION:
        problems.append(("V1", "manifest.json", -1, "simulator_version mismatch"))
    if manifest.get("catalogue_version") != CATALOGUE_VERSION:
        problems.append(("V1", "manifest.json", -1, "catalogue_version mismatch"))
    return problems


def _v2(episode: Any) -> list[tuple[str, str, int, str]]:
    problems = []
    for name, schema in TABLES.items():
        table = episode.tables[name]
        if table.num_columns == 0:
            problems.append(("V2", name, -1, "table missing"))
            continue
        if table.schema.names != schema.names:
            problems.append(("V2", name, -1, "column names differ from the schema"))
            continue
        for expected, actual in zip(schema.types, table.schema.types, strict=True):
            if expected != actual:
                problems.append(("V2", name, -1, f"type mismatch: {expected} != {actual}"))
    return problems


def _per_tick(episode: Any) -> int:
    """Agent rows recorded per tick: one per AMR plus one per claw station (D-022)."""
    return len(episode.layout.amr_starts) + len(episode.layout.claw_specs())


def _v3(episode: Any) -> list[tuple[str, str, int, str]]:
    problems = []
    rows = episode.trajectory
    ticks = [int(row["tick"]) for row in rows]
    if ticks != list(range(len(ticks))):
        problems.append(("V3", "trajectory.parquet", -1, "ticks are not contiguous from 0"))
    agents = episode.agent_steps
    names = tuple(f"amr_{index}" for index in range(len(episode.layout.amr_starts))) + tuple(
        f"claw_{index}" for index in range(len(episode.layout.claw_specs()))
    )
    per_tick = len(names)
    if len(agents) != per_tick * max(len(ticks) - 1, 0):
        problems.append(("V3", "agent_steps.parquet", -1, f"expected {per_tick} rows per tick"))
    for index, row in enumerate(agents):
        if row["agent"] not in names:
            problems.append(("V3", "agent_steps.parquet", index, f"bad agent {row['agent']}"))
        if int(row["tick"]) != index // per_tick:
            problems.append(("V3", "agent_steps.parquet", index, "ticks out of order"))
    return problems


def _v4(episode: Any) -> list[tuple[str, str, int, str]]:
    problems = []
    expected_state = vector_length(
        len(episode.layout.belts),
        len(episode.layout.amr_starts),
        len(episode.layout.claw_specs()),
        len(episode.layout.processors),
        len(episode.layout.infeed_buffers()),
    )
    for index, row in enumerate(episode.trajectory):
        if len(row["state"]) != expected_state:
            problems.append(
                ("V4", "trajectory.parquet", index, f"state length is not {expected_state}")
            )
    for index, row in enumerate(episode.agent_steps):
        is_claw = str(row["agent"]).startswith("claw_")
        length = 28 if is_claw else 34
        if len(row["obs"]) != length or len(row["next_obs"]) != length:
            problems.append(("V4", "agent_steps.parquet", index, "observation length wrong"))
        if len(row["mask"]) != (3 if is_claw else 7):
            problems.append(("V4", "agent_steps.parquet", index, "mask length wrong"))
        if len(row["reward_components"]) != 5:
            problems.append(("V4", "agent_steps.parquet", index, "reward components length"))
    return problems


def _v5(episode: Any) -> list[tuple[str, str, int, str]]:
    problems = []
    for index, row in enumerate(episode.agent_steps):
        mask = row["mask"]
        action = int(row["action"])
        valid = bool(row["action_valid"])
        executed = int(row["action_executed"])
        if not 0 <= action < len(mask):
            problems.append(("V5", "agent_steps.parquet", index, "action out of range"))
            continue
        if mask[action] != valid:
            problems.append(("V5", "agent_steps.parquet", index, "mask disagrees with validity"))
        if not valid and executed != 0:
            problems.append(("V5", "agent_steps.parquet", index, "invalid action not NOOP"))
        if not 0 <= executed < len(mask):
            problems.append(("V5", "agent_steps.parquet", index, "executed action out of range"))
    return problems


def _v6(episode: Any) -> list[tuple[str, str, int, str]]:
    problems = []
    for index, row in enumerate(episode.agent_steps):
        components = [int(value) for value in row["reward_components"]]
        if int(row["reward"]) != sum(components):
            problems.append(("V6", "agent_steps.parquet", index, "reward is not the sum"))
        checks = (
            components[0] >= 0 and components[0] % 1000 == 0,
            components[1] <= 0 and components[1] % 500 == 0,
            components[2] <= 0 and components[2] % 1000 == 0,
            components[3] <= 0 and components[3] % 2 == 0,
            components[4] in (0, -10),
        )
        if not all(checks):
            problems.append(
                ("V6", "agent_steps.parquet", index, "component outside allowed values")
            )
    return problems


def _v7(episode: Any) -> list[tuple[str, str, int, str]]:
    problems = []
    rows = episode.agent_steps
    last = len(rows) - _per_tick(episode)
    full = bool(episode.manifest.get("truncated", False))
    for index, row in enumerate(rows):
        if row["terminated"]:
            problems.append(("V7", "agent_steps.parquet", index, "terminated must be false"))
        expected = full and index >= last
        if bool(row["truncated"]) != expected:
            problems.append(("V7", "agent_steps.parquet", index, "truncated flag wrong"))
    trajectory = episode.trajectory
    if trajectory and int(trajectory[-1]["tick"]) != int(episode.manifest["ticks"]):
        problems.append(("V7", "trajectory.parquet", -1, "last tick != manifest ticks"))
    return problems


def _v8(episode: Any) -> list[tuple[str, str, int, str]]:
    problems = []
    rows = episode.agent_steps
    per_tick = _per_tick(episode)
    for index in range(0, max(len(rows) - per_tick, 0), per_tick):
        for offset in range(per_tick):
            current = rows[index + offset]
            following = rows[index + per_tick + offset]
            if current["next_obs"] != following["obs"]:
                problems.append(
                    ("V8", "agent_steps.parquet", index + offset, "next_obs != next obs")
                )
    return problems


def _v9(episode: Any) -> list[tuple[str, str, int, str]]:
    problems = []
    previous: list[int] | None = None
    for index, row in enumerate(episode.trajectory):
        state = [int(value) for value in row["state"]]
        counters = state[1 : 1 + len(COUNTER_NAMES)]
        arrivals, admitted, rejected = counters[0], counters[1], counters[2]
        if arrivals != admitted + rejected:
            problems.append(("V9", "trajectory.parquet", index, "conservation broken"))
        if previous is not None:
            for name, before, after in zip(
                ("arrivals", "admitted", "rejected", "delivered", "dropped"),
                previous[:5],
                counters[:5],
                strict=True,
            ):
                if after < before:
                    problems.append(("V9", "trajectory.parquet", index, f"{name} decreased"))
        previous = counters
        problems.extend(
            _v9_belts(state, index, admitted + int(counters[COUNTER_NAMES.index("combined")]))
        )
        layout = episode.layout or DEFAULT_LAYOUT
        first = amr_offset(state)
        cells = [
            (state[first + 1 + 4 * i], state[first + 2 + 4 * i]) for i in range(amr_count_of(state))
        ]
        for cell in cells:
            if not layout.standable(*cell):
                problems.append(("V9", "trajectory.parquet", index, "AMR on a non-standable cell"))
                break
        if len(set(cells)) != len(cells):
            problems.append(("V9", "trajectory.parquet", index, "AMRs share a cell"))
        claw = claw_offset(state)
        for slot in range(claw_count_of(state)):
            base = claw + 1 + 3 * slot
            if state[base] in (2, 3, 4) and state[base + 2] < 0:
                problems.append(("V9", "trajectory.parquet", index, "claw phase without payload"))
    return problems


def _v9_belts(state: list[int], index: int, admitted: int) -> list[tuple[str, str, int, str]]:
    """Validate every conveyor line block of one privileged vector."""
    problems: list[tuple[str, str, int, str]] = []
    limit = max(admitted, 1)
    for line in range(belt_count_of(state)):
        start = BELTS_START + BELT_BLOCK * line + 2
        slots = state[start : start + 5]
        if any(not -1 <= slot < limit for slot in slots):
            problems.append(("V9", "trajectory.parquet", index, f"belt {line} slot id invalid"))
        present = [slot for slot in slots if slot >= 0]
        if len(set(present)) != len(present):
            problems.append(("V9", "trajectory.parquet", index, f"duplicate box on belt {line}"))
    return problems


def _v10(episode: Any) -> list[tuple[str, str, int, str]]:
    problems = []
    events = episode.events
    horizon = int(episode.manifest["horizon"])
    ids = [int(row["event_id"]) for row in events]
    if len(set(ids)) != len(ids):
        problems.append(("V10", "events.parquet", -1, "duplicate event ids"))
    spans = {}
    space = episode.layout.target_space()
    for index, row in enumerate(events):
        if row["type"] not in EVENT_TYPE_NAMES:
            problems.append(("V10", "events.parquet", index, "unknown type"))
            continue
        type_index = EVENT_TYPE_NAMES.index(row["type"])
        try:
            target_index = space.index(row["target"])
        except UnknownTarget:
            problems.append(("V10", "events.parquet", index, "unknown target"))
            continue
        if target_index not in space.eligible(type_index):
            problems.append(("V10", "events.parquet", index, "ineligible target"))
        if int(row["target_index"]) != target_index:
            problems.append(("V10", "events.parquet", index, "target_index mismatch"))
        onset, end = int(row["onset"]), int(row["end"])
        if not 0 <= onset < end <= horizon:
            problems.append(("V10", "events.parquet", index, "onset/end outside [0, horizon]"))
        if int(row["duration"]) != end - onset:
            problems.append(("V10", "events.parquet", index, "duration mismatch"))
        spans[int(row["event_id"])] = (onset, end)
    for row in episode.trajectory:
        tick = int(row["tick"])
        expected = sorted(
            event_id for event_id, (onset, end) in spans.items() if onset <= tick < end
        )
        if list(row["active_events"]) != expected:
            problems.append(("V10", "trajectory.parquet", tick, "active_events mismatch"))
    return problems


def _v11(episode: Any) -> list[tuple[str, str, int, str]]:
    manifest = episode.manifest
    seeds = manifest["seeds"]
    digest = chain_start(
        str(manifest["scenario_hash"]),
        (seeds["world"], seeds["events"], seeds["sensor"], seeds["controller"]),
    )
    for row in episode.trajectory:
        if int(row["tick"]) == 0:
            continue
        digest = chain_next(digest, str(row["state_hash"]))
    problems = []
    if digest != manifest["chain_digest"]:
        problems.append(("V11", "manifest.json", -1, "chain digest does not recompute"))
    if digest != episode.summary.get("chain_digest"):
        problems.append(("V11", "summary.json", -1, "summary chain digest mismatch"))
    return problems


def _v12(episode: Any) -> list[tuple[str, str, int, str]]:
    problems: list[tuple[str, str, int, str]] = []
    level = int(episode.manifest["observation_level"])
    if level == 0:
        return problems
    for index, row in enumerate(episode.agent_steps):
        start = 14 if str(row["agent"]).startswith("claw_") else 20
        for name in ("obs", "next_obs"):
            if any(int(value) != 0 for value in row[name][start:]):
                problems.append(("V12", "agent_steps.parquet", index, "oracle data at level 1/2"))
                break
    return problems


def _v13(episode: Any) -> list[tuple[str, str, int, str]]:
    rebuilt = build_summary(
        episode.trajectory,
        episode.agent_steps,
        episode.events,
        episode.boxes,
        str(episode.summary.get("chain_digest", "")),
    )
    problems = []
    for key, value in rebuilt.items():
        if episode.summary.get(key) != value:
            problems.append(("V13", "summary.json", -1, f"{key} disagrees with the tables"))
    return problems


__all__ = ["CHECK_IDS", "validate_shallow"]
