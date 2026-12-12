"""Episode table schemas (docs/07 section 5). Single definition site for columns."""

from __future__ import annotations

import pyarrow as pa


def _schema(fields: list[tuple[str, pa.DataType]]) -> pa.Schema:
    return pa.schema(fields)


TRAJECTORY_SCHEMA = _schema(
    [
        ("tick", pa.int32()),
        ("state_hash", pa.string()),
        ("state", pa.list_(pa.int32())),
        ("active_events", pa.list_(pa.int32())),
    ]
)

AGENT_STEPS_SCHEMA = _schema(
    [
        ("tick", pa.int32()),
        ("agent", pa.string()),
        ("obs", pa.list_(pa.int32())),
        ("mask", pa.list_(pa.bool_())),
        ("action", pa.int8()),
        ("action_valid", pa.bool_()),
        ("action_executed", pa.int8()),
        ("action_source", pa.string()),
        ("controller_id", pa.string()),
        ("reward", pa.int32()),
        ("reward_components", pa.list_(pa.int32())),
        ("next_obs", pa.list_(pa.int32())),
        ("terminated", pa.bool_()),
        ("truncated", pa.bool_()),
    ]
)

EVENTS_SCHEMA = _schema(
    [
        ("event_id", pa.int32()),
        ("type", pa.string()),
        ("family", pa.string()),
        ("target", pa.string()),
        ("target_index", pa.int32()),
        ("onset", pa.int32()),
        ("end", pa.int32()),
        ("duration", pa.int32()),
        ("severity", pa.int32()),
        ("params", pa.string()),
        ("source", pa.string()),
        ("recovery", pa.string()),
    ]
)

BOXES_SCHEMA = pa.schema(
    [
        ("box_id", pa.int32()),
        ("arrival_tick", pa.int32()),
        ("final_status", pa.int32()),
        ("material", pa.int32()),
        ("processed", pa.int32()),
        ("delivered_tick", pa.int32()),
        ("shipped_tick", pa.int32()),
        ("time_in_system", pa.int32()),
    ]
)

TABLES = {
    "trajectory.parquet": TRAJECTORY_SCHEMA,
    "agent_steps.parquet": AGENT_STEPS_SCHEMA,
    "events.parquet": EVENTS_SCHEMA,
    "boxes.parquet": BOXES_SCHEMA,
}

REQUIRED_FILES = (
    "manifest.json",
    "scenario.yaml",
    "trajectory.parquet",
    "agent_steps.parquet",
    "events.parquet",
    "boxes.parquet",
    "summary.json",
)

MANIFEST_KEYS = (
    "schema_version",
    "simulator_version",
    "catalogue_version",
    "reward_spec",
    "episode_id",
    "scenario_name",
    "scenario_hash",
    "seeds",
    "observation_level",
    "horizon",
    "ticks",
    "truncated",
    "controllers",
    "human_involved",
    "backend",
    "chain_digest",
    "assumptions_note",
    "created_utc",
)

TRUNCATED_COMPARISON_KEYS = ("backend", "created_utc")

__all__ = [
    "AGENT_STEPS_SCHEMA",
    "BOXES_SCHEMA",
    "EVENTS_SCHEMA",
    "MANIFEST_KEYS",
    "REQUIRED_FILES",
    "TABLES",
    "TRAJECTORY_SCHEMA",
]
