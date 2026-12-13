"""Static entity catalogue: constants, layout cells, event types (docs/04, docs/06).

Nothing here holds runtime state. One definition site per fact.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Final

from fleetforge.catalogue.targets import DEFAULT_BELT_COUNT, TargetSpace

# --- Space and time (docs/04 section 1) -----------------------------------
GRID_WIDTH: Final = 20
GRID_HEIGHT: Final = 12
HORIZON: Final = 600

# --- Constants (docs/04 section 3) ----------------------------------------
BELT_SLOTS: Final = 5
BELT_PERIOD_PERMILLE: Final = 2000
BELT_NOMINAL_SPEED: Final = 1000
INFEED_CAPACITY: Final = 6
STAGING_CAPACITY: Final = 2
SHELF_CAPACITY: Final = 200
ARRIVAL_PERMILLE: Final = 90
CLAW_ACQUIRE_TICKS: Final = 2
CLAW_TRANSFER_TICKS: Final = 3
AMR_COUNT: Final = 2
WARMUP_TICKS: Final = 30

# --- Layout default_workflow (docs/04 section 2) ---------------------------
LAYOUT_ID: Final = "default_workflow"
INFEED_BUFFER: Final = (1, 5)
INFEED_PICK: Final = (2, 5)
BELT_LOAD: Final = (3, 5)
BELT_A_CELLS: Final = tuple((x, 5) for x in range(4, 9))
BELT_B_CELLS: Final = tuple((x, 5) for x in range(9, 14))
CLAW_BASE: Final = (14, 5)
STAGING_CELL: Final = (15, 5)
STAGING_PICK: Final = (16, 5)
SHELF_DROP: Final = (17, 5)
SHELF_CELLS: Final = tuple((x, y) for x in (18, 19) for y in range(3, 9))
OBSTACLES: Final = ((7, 8), (8, 8), (11, 2), (12, 2))
AMR_START: Final = ((2, 7), (16, 7))

BLOCKED_CELLS: Final = frozenset(
    {INFEED_BUFFER, *BELT_A_CELLS, *BELT_B_CELLS, CLAW_BASE, STAGING_CELL, *SHELF_CELLS, *OBSTACLES}
)

# --- Agents (docs/05 section 1) -------------------------------------------
MAX_AMR_COUNT: Final = 6
MAX_CLAW_COUNT: Final = 3
CLAW_COUNT: Final = 1
AGENTS: Final = ("amr_0", "amr_1", "claw_0")
AMR_AGENTS: Final = ("amr_0", "amr_1")

# --- Factory lanes (docs/04 sections 1 and 2) ------------------------------
MAX_SPAWN_COUNT: Final = 3
SPAWN_CAPACITY: Final = INFEED_CAPACITY


@lru_cache(maxsize=32)
def agent_names(amr_count: int = AMR_COUNT, claw_count: int = CLAW_COUNT) -> tuple[str, ...]:
    """Agent ids for ``amr_count`` AMRs then ``claw_count`` claw stations, in fixed order."""
    return (
        *(f"amr_{index}" for index in range(amr_count)),
        *(f"claw_{index}" for index in range(claw_count)),
    )


def amr_index(agent: str) -> int:
    """Index of an ``amr_N`` id, or -1 for a claw."""
    if not agent.startswith("amr_"):
        return -1
    return int(agent.split("_", 1)[1])


def claw_index(agent: str) -> int:
    """Index of a ``claw_N`` id, or -1 for an AMR."""
    if not agent.startswith("claw_"):
        return -1
    return int(agent.split("_", 1)[1])


CONTROLLER_SOURCES: Final[dict[str, str]] = {
    "fixed_roles": "scripted",
    "greedy_nearest": "heuristic",
    "recovery_aware": "heuristic",
    "random_valid": "random",
    "idle": "scripted",
    "human": "human",
}

AMR_ACTIONS: Final = ("NOOP", "UP", "DOWN", "LEFT", "RIGHT", "PICK", "DROP")
CLAW_ACTIONS: Final = ("NOOP", "PICK", "RELEASE")

AMR_NOOP: Final = 0
AMR_UP: Final = 1
AMR_DOWN: Final = 2
AMR_LEFT: Final = 3
AMR_RIGHT: Final = 4
AMR_PICK: Final = 5
AMR_DROP: Final = 6

CLAW_NOOP: Final = 0
CLAW_PICK: Final = 1
CLAW_RELEASE: Final = 2

MOVE_DELTAS: Final = {1: (0, -1), 2: (0, 1), 3: (-1, 0), 4: (1, 0)}

# --- Box status (docs/04 section 4) ---------------------------------------
STATUS_INFEED: Final = 0
STATUS_ON_BELT: Final = 1
STATUS_HELD: Final = 2
STATUS_STAGING: Final = 3
STATUS_CARRIED: Final = 4
STATUS_DELIVERED: Final = 5
STATUS_DROPPED: Final = 6
STATUS_ASSEMBLING: Final = 7
STATUS_SHIPPED: Final = 8
STATUS_CONSUMED: Final = 9
STATUS_REFINING: Final = 10
BOX_STATUS_NAMES: Final = (
    "INFEED",
    "ON_BELT",
    "HELD",
    "STAGING",
    "CARRIED",
    "DELIVERED",
    "DROPPED",
    "ASSEMBLING",
    "SHIPPED",
    "CONSUMED",
    "REFINING",
)

# --- Claw phases (docs/04 section 4) --------------------------------------
CLAW_IDLE: Final = 0
CLAW_ACQUIRING: Final = 1
CLAW_HOLDING: Final = 2
CLAW_TRANSFERRING: Final = 3
CLAW_RELEASING: Final = 4
CLAW_PHASE_NAMES: Final = ("IDLE", "ACQUIRING", "HOLDING", "TRANSFERRING", "RELEASING")

# --- Counters (docs/04 section 4) -----------------------------------------
COUNTER_NAMES: Final = (
    "arrivals",
    "admitted",
    "rejected",
    "delivered",
    "dropped",
    "grasp_failures",
    "blocked_moves",
    "invalid_actions",
    "exit_supply",
    "exit_transport",
    "exit_transfer",
    "combined",
    "shipped",
)

# --- Overlay defaults (docs/06 section 2) ---------------------------------
NEUTRAL_GRASP_FAIL: Final = 0
NEUTRAL_PAYLOAD_DROP: Final = 0
NEUTRAL_AMR_UNAVAIL: Final = 0
NEUTRAL_DEMAND_MULT: Final = 1000
NEUTRAL_SENSOR_MASK: Final = 0

# --- Event types (docs/06 section 1) --------------------------------------
EVENT_TYPE_NAMES: Final = (
    "belt_slowdown",
    "belt_jam",
    "claw_grasp_failure",
    "claw_payload_drop",
    "amr_unavailable",
    "demand_surge",
    "sensor_dropout",
    "machine_breakdown",
)
EVENT_FAMILY_NAMES: Final = ("conveyor", "claw", "amr", "demand", "sensor")
EVENT_TYPE_FAMILY: Final = (
    "conveyor",
    "conveyor",
    "claw",
    "claw",
    "amr",
    "demand",
    "sensor",
    "conveyor",
)
# The target space depends on the layout (docs/06 section 3, decision D-037). The
# constants below are the two-line, two-AMR view; code that knows the layout uses
# ``fleetforge.catalogue.targets.TargetSpace`` instead.
DEFAULT_TARGET_SPACE: Final = TargetSpace(DEFAULT_BELT_COUNT, AMR_COUNT)
TARGET_NAMES: Final = tuple(
    DEFAULT_TARGET_SPACE.name(index) for index in range(DEFAULT_TARGET_SPACE.size)
)
EVENT_ELIGIBLE_TARGETS: Final = tuple(
    DEFAULT_TARGET_SPACE.eligible(index) for index in range(len(EVENT_TYPE_NAMES))
)
FIXED_SEVERITY_TYPES: Final = frozenset({1, 4, 6, 7})
DEFAULT_SEVERITY_BANDS: Final = (
    (300, 700),
    (0, 0),
    (300, 700),
    (200, 500),
    (1000, 1000),
    (2000, 3000),
    (1000, 1000),
    (0, 0),
)
DEFAULT_DURATION_BANDS: Final = (
    (20, 60),
    (10, 30),
    (30, 80),
    (20, 60),
    (20, 60),
    (30, 80),
    (15, 40),
    (20, 60),
)
EVENT_TYPE_INDEX: Final = {name: i for i, name in enumerate(EVENT_TYPE_NAMES)}

# --- Stages (docs/06 section 7) -------------------------------------------
STAGE_NAMES: Final = ("supply", "transport", "transfer", "takeaway")
STAGE_ROOT_BY_TARGET: Final = {
    index: DEFAULT_TARGET_SPACE.roots(index) for index in range(DEFAULT_TARGET_SPACE.size)
}

__all__ = [name for name in dir() if name.isupper()] + [
    "BLOCKED_CELLS",
    "DEFAULT_TARGET_SPACE",
    "EVENT_TYPE_INDEX",
    "STAGE_ROOT_BY_TARGET",
    "agent_names",
    "amr_index",
    "claw_index",
]


def standable(x: int, y: int) -> bool:
    """True when an AMR may occupy cell (x, y) (docs/04 section 2)."""
    if not (0 <= x < GRID_WIDTH and 0 <= y < GRID_HEIGHT):
        return False
    return (x, y) not in BLOCKED_CELLS


def in_grid(x: int, y: int) -> bool:
    """True when the cell is inside the grid."""
    return 0 <= x < GRID_WIDTH and 0 <= y < GRID_HEIGHT
