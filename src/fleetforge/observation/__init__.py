"""Observation layer: layouts, builders, history (docs/03 layer 7)."""

from fleetforge.observation.builders import build_observation, build_observations
from fleetforge.observation.history import History, history_from_rows, remote_snapshot
from fleetforge.observation.layout import (
    AMR_FIELDS,
    AMR_OBS_LENGTH,
    CLAW_FIELDS,
    CLAW_OBS_LENGTH,
    field_index,
    field_names,
    observation_length,
    oracle_indices,
)

__all__ = [
    "AMR_FIELDS",
    "AMR_OBS_LENGTH",
    "CLAW_FIELDS",
    "CLAW_OBS_LENGTH",
    "History",
    "build_observation",
    "build_observations",
    "field_index",
    "field_names",
    "history_from_rows",
    "observation_length",
    "oracle_indices",
    "remote_snapshot",
]
