"""Privileged state vector (docs/09 section 3).

The front half is the fixed legacy view: prefix, one entry per spawn, seven integers per line,
staging, the AMR block. The factory tail describes the rest: every claw, every refiner and every
spawn point, so the viewer can draw a floor with more than one of each.

Layout of the vector:

| block | width |
| --- | --- |
| tick | 1 |
| counters | 13 |
| infeed count and flat queue | 1 + 6 |
| belt count | 1 |
| belts (speed, progress, 5 slots) | 7 each |
| staging count and ids | 1 + 2 |
| AMR count | 1 |
| AMRs (x, y, carrying, processed) | 4 each |
| claw count | 1 |
| claws (phase, timer, held box) | 3 each |
| refiner count | 1 |
| refiners (state, box, timer) | 3 each |
| spawn count | 1 |
| spawns (count, then 2 ids) | 3 each |
| overlays + active event count | 6 |
| van (phase, timer, load) | 3 |
"""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    BELT_SLOTS,
    COUNTER_NAMES,
    INFEED_CAPACITY,
    SPAWN_CAPACITY,
    STAGING_CAPACITY,
)
from fleetforge.world.state import World

BELT_BLOCK = BELT_SLOTS + 2
BELT_COUNT_INDEX = 1 + len(COUNTER_NAMES) + 1 + INFEED_CAPACITY
BELTS_START = BELT_COUNT_INDEX + 1
SPAWN_BLOCK = 1 + SPAWN_CAPACITY
SPAWN_BLOCK = 1 + SPAWN_CAPACITY
VAN_TAIL = 3
OVERLAY_COUNT = 5


def vector_length(
    belt_count: int,
    amr_count: int,
    claw_count: int = 1,
    processor_count: int = 0,
    spawn_count: int = 1,
) -> int:
    """Length of the privileged vector for a floor with these counts."""
    return (
        BELTS_START
        + BELT_BLOCK * belt_count
        + 1
        + STAGING_CAPACITY
        + 1
        + 4 * amr_count
        + 1
        + 3 * claw_count
        + 1
        + 3 * processor_count
        + 1
        + SPAWN_BLOCK * spawn_count
        + OVERLAY_COUNT
        + 1
        + VAN_TAIL
    )


VECTOR_LENGTH = vector_length(2, 2)


def _slots(slots: list[int]) -> list[int]:
    """Pad a shortened conveyor line to the fixed five-slot schema (docs/07 section 3)."""
    return slots + [-1] * (BELT_SLOTS - len(slots))


def privileged_vector(world: World) -> list[int]:
    """The derived ground-truth view used by the recorder, replay, env and viewer."""
    counters = world.counters.as_dict()
    flat = [box_id for queue in world.infeed_buffers for box_id in queue]
    infeed = flat[:INFEED_CAPACITY] + [-1] * (INFEED_CAPACITY - len(flat[:INFEED_CAPACITY]))
    staging = list(world.staging) + [-1] * (STAGING_CAPACITY - len(world.staging))
    vector: list[int] = [world.tick]
    vector.extend(counters[name] for name in COUNTER_NAMES)
    vector.append(world.infeed_count())
    vector.extend(infeed)
    vector.append(len(world.belts))
    for belt in world.belts:
        vector.append(belt.speed)
        vector.append(belt.progress)
        vector.extend(_slots(belt.slots))
    vector.append(len(world.staging))
    vector.extend(staging)
    vector.append(len(world.amrs))
    for amr in world.amrs:
        processed = world.boxes[amr.carrying].processed if amr.carrying >= 0 else 0
        vector.extend([amr.x, amr.y, amr.carrying, processed])
    vector.append(len(world.claws))
    for claw in world.claws:
        vector.extend([claw.phase, claw.timer, claw.held_box])
    vector.append(len(world.processors))
    for processor in world.processors:
        vector.extend([processor.state_code(), processor.box, processor.timer])
    vector.append(len(world.infeed_buffers))
    for queue in world.infeed_buffers:
        vector.append(len(queue))
        ids = list(queue) + [-1] * (SPAWN_CAPACITY - len(queue))
        vector.extend(ids[:SPAWN_CAPACITY])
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


def amr_offset(state: list[int]) -> int:
    """Index of the AMR count in a privileged vector."""
    return BELTS_START + BELT_BLOCK * belt_count_of(state) + 1 + STAGING_CAPACITY


def amr_count_of(state: list[int]) -> int:
    """AMR count encoded in a privileged vector."""
    return int(state[amr_offset(state)])


def claw_offset(state: list[int]) -> int:
    """Index of the claw count in a privileged vector."""
    return amr_offset(state) + 1 + 4 * amr_count_of(state)


def claw_count_of(state: list[int]) -> int:
    """Claw count encoded in a privileged vector."""
    return int(state[claw_offset(state)])


def processor_offset(state: list[int]) -> int:
    """Index of the refiner count in a privileged vector."""
    return claw_offset(state) + 1 + 3 * claw_count_of(state)


def processor_count_of(state: list[int]) -> int:
    """Refiner count encoded in a privileged vector."""
    return int(state[processor_offset(state)])


def spawn_offset(state: list[int]) -> int:
    """Index of the spawn point count in a privileged vector."""
    return processor_offset(state) + 1 + 3 * processor_count_of(state)


def spawn_count_of(state: list[int]) -> int:
    """Spawn point count encoded in a privileged vector."""
    return int(state[spawn_offset(state)])


def overlay_offset(state: list[int]) -> int:
    """Index of the overlay block in a privileged vector."""
    return spawn_offset(state) + 1 + SPAWN_BLOCK * spawn_count_of(state)


def van_offset(state: list[int]) -> int:
    """Index of the van block in a privileged vector."""
    return len(state) - VAN_TAIL


def counter_index(name: str) -> int:
    """Index of a counter in a privileged vector."""
    return 1 + COUNTER_NAMES.index(name)


def vector_index(name: str) -> int:
    """Named index into a two-line privileged vector for the fields the viewer needs."""
    names = ["tick", *COUNTER_NAMES, "infeed_count"]
    names += [f"infeed_{i}" for i in range(INFEED_CAPACITY)]
    names += ["belt_count"]
    for line in range(2):
        names += [f"belt_{line}_speed", f"belt_{line}_progress"]
        names += [f"belt_{line}_slot_{i}" for i in range(BELT_SLOTS)]
    names += ["staging_count"]
    names += [f"staging_{i}" for i in range(STAGING_CAPACITY)]
    names += ["amr_count"]
    for amr in range(2):
        names += [f"amr_{amr}_{field}" for field in ("x", "y", "carrying", "processed")]
    names += ["claw_count", "claw_phase", "claw_timer", "claw_held_box"]
    names += ["refiner_count"]
    names += ["spawn_count", "spawn_0_count", "spawn_0_a", "spawn_0_b"]
    names += ["grasp_fail", "payload_drop", "amr_unavail", "demand_mult", "sensor_mask"]
    names += ["active_event_count", "van_phase", "van_timer", "van_load"]
    return names.index(name)


__all__ = [
    "BELT_BLOCK",
    "BELT_COUNT_INDEX",
    "BELTS_START",
    "SPAWN_BLOCK",
    "VAN_TAIL",
    "VECTOR_LENGTH",
    "amr_count_of",
    "amr_offset",
    "belt_count_of",
    "claw_count_of",
    "claw_offset",
    "counter_index",
    "overlay_offset",
    "privileged_vector",
    "processor_count_of",
    "processor_offset",
    "spawn_count_of",
    "spawn_offset",
    "van_offset",
    "vector_index",
    "vector_length",
]
