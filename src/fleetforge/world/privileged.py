"""Privileged state vector of 53 integers (docs/09 section 3)."""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    BELT_SLOTS,
    COUNTER_NAMES,
    INFEED_CAPACITY,
    STAGING_CAPACITY,
)
from fleetforge.world.state import World

VECTOR_LENGTH = 53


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
    vector.append(world.belt_a.speed)
    vector.append(world.belt_a.progress)
    vector.extend(_slots(world.belt_a.slots))
    vector.append(world.belt_b.speed)
    vector.append(world.belt_b.progress)
    vector.extend(_slots(world.belt_b.slots))
    vector.append(world.claw.phase)
    vector.append(world.claw.timer)
    vector.append(world.claw.held_box)
    vector.append(len(world.staging))
    vector.extend(staging)
    for amr in world.amrs[:2]:
        carrying_processed = 0
        if amr.carrying >= 0:
            carrying_processed = world.boxes[amr.carrying].processed
        vector.extend([amr.x, amr.y, amr.carrying, carrying_processed])
    vector.append(world.overlays.grasp_fail)
    vector.append(world.overlays.payload_drop)
    vector.append(world.overlays.amr_unavail)
    vector.append(world.overlays.demand_mult)
    vector.append(world.overlays.sensor_mask)
    vector.append(len(world.active_events))
    # Extension beyond the 53 base fields: four integers per extra AMR (D-022).
    for amr in world.amrs[2:]:
        processed = world.boxes[amr.carrying].processed if amr.carrying >= 0 else 0
        vector.extend([amr.x, amr.y, amr.carrying, processed])
    return vector


def vector_index(name: str) -> int:
    """Named index into the privileged vector for the fields the viewer needs."""
    names = ["tick", *COUNTER_NAMES, "infeed_count"]
    names += [f"infeed_{i}" for i in range(INFEED_CAPACITY)]
    names += ["belt_a_speed", "belt_a_progress"]
    names += [f"belt_a_slot_{i}" for i in range(5)]
    names += ["belt_b_speed", "belt_b_progress"]
    names += [f"belt_b_slot_{i}" for i in range(5)]
    names += ["claw_phase", "claw_timer", "claw_held_box", "staging_count"]
    names += [f"staging_{i}" for i in range(STAGING_CAPACITY)]
    names += ["amr_0_x", "amr_0_y", "amr_0_carrying", "amr_0_processed"]
    names += ["amr_1_x", "amr_1_y", "amr_1_carrying", "amr_1_processed"]
    names += ["grasp_fail", "payload_drop", "amr_unavail", "demand_mult", "sensor_mask"]
    names += ["active_event_count"]
    return names.index(name)


__all__ = ["VECTOR_LENGTH", "privileged_vector", "vector_index"]
