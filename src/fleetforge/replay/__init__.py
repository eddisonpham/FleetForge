"""Replay: exact and counterfactual runs, deep validation (docs/03 layer 12)."""

from fleetforge.replay.counterfactual import (
    CounterfactualResult,
    labels_for_all,
    replay_counterfactual,
)
from fleetforge.replay.exact import ReplayResult, replay_exact
from fleetforge.replay.validation import validate_episode

__all__ = [
    "CounterfactualResult",
    "ReplayResult",
    "labels_for_all",
    "replay_counterfactual",
    "replay_exact",
    "validate_episode",
]
