"""Observation field layouts (docs/05 section 4). Single definition site for indices."""

from __future__ import annotations

from fleetforge.catalogue.entities import AGENTS, INFEED_CAPACITY

AMR_OBS_LENGTH = 34
CLAW_OBS_LENGTH = 28

AMR_FIELDS: tuple[str, ...] = (
    "tick_permille",
    "own_x",
    "own_y",
    "own_carrying",
    "own_unavailable",
    "at_infeed_pick",
    "at_belt_load",
    "at_staging_pick",
    "at_shelf_drop",
    "peer_x",
    "peer_y",
    "peer_carrying",
    "infeed_count",
    "belt_a_count",
    "belt_b_count",
    "claw_phase",
    "staging_count",
    "belt_b_end_occupied",
    "belt_a_entry_free",
    "delivered_count",
    *(f"fault_flag_{index}" for index in range(7)),
    *(f"fault_severity_{index}" for index in range(7)),
)

CLAW_FIELDS: tuple[str, ...] = (
    "tick_permille",
    "claw_phase",
    "claw_timer",
    "holding",
    "belt_b_end_occupied",
    "belt_b_count",
    "belt_a_count",
    "staging_count",
    "staging_free",
    "infeed_count",
    "amr0_x",
    "amr0_y",
    "amr1_x",
    "amr1_y",
    *(f"fault_flag_{index}" for index in range(7)),
    *(f"fault_severity_{index}" for index in range(7)),
)

AMR_LOCAL_INDICES = frozenset(range(0, 9))
AMR_REMOTE_INDICES = frozenset(range(9, 20))
AMR_ORACLE_INDICES = frozenset(range(20, 34))
CLAW_LOCAL_INDICES = frozenset(range(0, 5))
CLAW_REMOTE_INDICES = frozenset(range(5, 14))
CLAW_ORACLE_INDICES = frozenset(range(14, 28))

LAYOUTS = {
    "amr_0": AMR_FIELDS,
    "amr_1": AMR_FIELDS,
    "claw_0": CLAW_FIELDS,
}

REMOTE_INDICES = {
    "amr_0": AMR_REMOTE_INDICES,
    "amr_1": AMR_REMOTE_INDICES,
    "claw_0": CLAW_REMOTE_INDICES,
}
LOCAL_INDICES = {
    "amr_0": AMR_LOCAL_INDICES,
    "amr_1": AMR_LOCAL_INDICES,
    "claw_0": CLAW_LOCAL_INDICES,
}

ORACLE_START = 20


def observation_length(agent: str) -> int:
    """Vector length for one agent (34 for AMRs, 28 for the claw)."""
    return CLAW_OBS_LENGTH if agent == "claw_0" else AMR_OBS_LENGTH


def field_names(agent: str) -> tuple[str, ...]:
    """Field names in index order for one agent."""
    return LAYOUTS[agent]


def field_index(agent: str, name: str) -> int:
    """Index of one named field."""
    return LAYOUTS[agent].index(name)


def oracle_indices(agent: str) -> frozenset[int]:
    """Indices of the privileged oracle block."""
    return CLAW_ORACLE_INDICES if agent == "claw_0" else AMR_ORACLE_INDICES


__all__ = [
    "AGENTS",
    "AMR_FIELDS",
    "AMR_LOCAL_INDICES",
    "AMR_OBS_LENGTH",
    "AMR_ORACLE_INDICES",
    "AMR_REMOTE_INDICES",
    "CLAW_FIELDS",
    "CLAW_LOCAL_INDICES",
    "CLAW_OBS_LENGTH",
    "CLAW_ORACLE_INDICES",
    "CLAW_REMOTE_INDICES",
    "INFEED_CAPACITY",
    "LAYOUTS",
    "LOCAL_INDICES",
    "ORACLE_START",
    "REMOTE_INDICES",
    "field_index",
    "field_names",
    "observation_length",
    "oracle_indices",
]
