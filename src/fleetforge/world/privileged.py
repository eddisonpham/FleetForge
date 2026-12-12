"""Privileged state vector (docs/09 section 3).

The vector starts with a prefix (tick, every counter, infeed, line count), then one
seven-integer block per conveyor line (speed, progress, five slots), the claw, staging, four
integers per AMR, the overlays, the active-event count and the van block
(phase, timer, load). A layout with two lines and two AMRs therefore produces 59 integers;
extra lines add seven each and extra AMRs add four each.
"""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    BELT_SLOTS,
    COUNTER_NAMES,
    INFEED_CAPACITY,
    STAGING_CAPACITY,
)
from fleetforge.world.state import World

BELT_BLOCK = BELT_SLOTS + 2
BELT_COUNT_INDEX = 1 + len(COUNTER_NAMES) + 1 + INFEED_CAPACITY
BELTS_START = BELT_COUNT_INDEX + 1
VAN_TAIL = 3


def vector_length(belt_count: int, amr_count: int) -> int:
    """Length of the privileged vector for a layout with these counts."""
    blocks = 3 + 1 + STAGING_CAPACITY + 4 * amr_count + 6 + VAN_TAIL
    return BELTS_START + BELT_BLOCK * belt_count + blocks


VECTOR_LENGTH = vector_length(2, 2)


def _slots(slots: list[int]) -> list[int]:
    """Pad a shortened conveyor line to the fixed five-slot schema (docs/07 section 3)."""
    return slots + [-1] * (BELT_SLOTS - len(slots))


def privileged_vector(world: World) -> list[int]:
    """The derived ground-truth view used by the recorder, replay, env and viewer."""
    counters = world.counters.as_dict()
    infeed = list(world.infeed) + [-1] * (INFEED_CAPACITY - len(world.infeed))
    staging = list(world.staging) + [-1] * (STAGING_CAPACITY - len(world.staging))
    vector: list[int] = [world.tick]
    vector.extend(counters[name] for name in COUNTER_NAMES)
    vector.append(len(world.infeed))
    vector.extend(infeed)
    vector.append(len(world.belts))
    for belt in world.belts:
        vector.append(belt.speed)
        vector.append(belt.progress)
        vector.extend(_slots(belt.slots))
    vector.append(world.claw.phase)
    vector.append(world.claw.timer)
    vector.append(world.claw.held_box)
    vector.append(len(world.staging))
    vector.extend(staging)
    for amr in world.amrs:
        processed = world.boxes[amr.carrying].processed if amr.carrying >= 0 else 0
        vector.extend([amr.x, amr.y, amr.carrying, processed])
    vector.append(world.overlays.grasp_fail)
    vector.append(world.overlays.payload_drop)
    vector.append(world.overlays.amr_unavail)
    vector.append(world.overlays.demand_mult)
    vector.append(world.overlays.sensor_mask)
    vector.append(len(world.active_events))
    vector.append(world.van.phase)
    vector.append(world.van.timer)
    vector.append(world.van.load)
    return vector


def belt_count_of(state: list[int]) -> int:
    """Conveyor line count encoded in a privileged vector."""
    return int(state[BELT_COUNT_INDEX])


def claw_offset(state: list[int]) -> int:
    """Index of the claw phase in a privileged vector."""
    return BELTS_START + BELT_BLOCK * belt_count_of(state)


def amr_offset(state: list[int]) -> int:
    """Index of the first AMR block in a privileged vector."""
    return claw_offset(state) + 3 + 1 + STAGING_CAPACITY


def van_offset(state: list[int]) -> int:
    """Index of the van block in a privileged vector."""
    return len(state) - VAN_TAIL


def counter_index(name: str) -> int:
    """Index of a counter in a privileged vector."""
    return 1 + COUNTER_NAMES.index(name)


def vector_index(name: str) -> int:
    """Named index into the two-line privileged vector for the fields the viewer needs."""
    names = ["tick", *COUNTER_NAMES, "infeed_count"]
    names += [f"infeed_{i}" for i in range(INFEED_CAPACITY)]
    names += ["belt_count"]
    for line in range(2):
        names += [f"belt_{line}_speed", f"belt_{line}_progress"]
        names += [f"belt_{line}_slot_{i}" for i in range(BELT_SLOTS)]
    names += ["claw_phase", "claw_timer", "claw_held_box", "staging_count"]
    names += [f"staging_{i}" for i in range(STAGING_CAPACITY)]
    for amr in range(2):
        names += [f"amr_{amr}_{field}" for field in ("x", "y", "carrying", "processed")]
    names += ["grasp_fail", "payload_drop", "amr_unavail", "demand_mult", "sensor_mask"]
    names += ["active_event_count", "van_phase", "van_timer", "van_load"]
    return names.index(name)


__all__ = [
    "BELT_BLOCK",
    "BELT_COUNT_INDEX",
    "BELTS_START",
    "VAN_TAIL",
    "VECTOR_LENGTH",
    "amr_offset",
    "belt_count_of",
    "claw_offset",
    "counter_index",
    "privileged_vector",
    "van_offset",
    "vector_index",
    "vector_length",
]
