"""Canonical state and its exact serialization (docs/07 section 3)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from fleetforge.world.state import World


def canonical_state(world: World) -> dict[str, Any]:
    """The canonical state dictionary; every implementation must emit exactly this."""
    return {
        "tick": int(world.tick),
        "counters": world.counters.as_dict(),
        "infeeds": [[int(value) for value in queue] for queue in world.infeed_buffers],
        "belts": [
            {
                "slots": [int(value) for value in belt.slots],
                "progress": int(belt.progress),
                "speed": int(belt.speed),
            }
            for belt in world.belts
        ],
        "claws": [
            {
                "phase": int(claw.phase),
                "timer": int(claw.timer),
                "held_box": int(claw.held_box),
            }
            for claw in world.claws
        ],
        "processors": [
            {
                "id": processor.id,
                "belt": int(processor.belt),
                "box": int(processor.box),
                "timer": int(processor.timer),
                "broken": bool(processor.broken),
            }
            for processor in world.processors
        ],
        "staging": [int(value) for value in world.staging],
        "assembler": [int(value) for value in world.assembler],
        "van": {
            "phase": int(world.van.phase),
            "timer": int(world.van.timer),
            "load": int(world.van.load),
        },
        "amrs": [
            {"x": int(amr.x), "y": int(amr.y), "carrying": int(amr.carrying)} for amr in world.amrs
        ],
        "boxes": [
            {
                "id": int(box.id),
                "status": int(box.status),
                "material": int(box.material),
                "processed": int(box.processed),
                "arrival_tick": int(box.arrival_tick),
                "delivered_tick": int(box.delivered_tick),
                "shipped_tick": int(box.shipped_tick),
            }
            for box in world.boxes
        ],
        "overlays": {
            "grasp_fail": int(world.overlays.grasp_fail),
            "payload_drop": int(world.overlays.payload_drop),
            "amr_unavail": int(world.overlays.amr_unavail),
            "demand_mult": int(world.overlays.demand_mult),
            "sensor_mask": int(world.overlays.sensor_mask),
            "machine_mask": int(world.overlays.machine_mask),
        },
        "active_events": sorted(int(value) for value in world.active_events),
    }


def canonical_json(obj: Any) -> str:
    """Canonical JSON: sorted keys, no whitespace, ASCII, plain decimal integers."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def state_bytes(world: World) -> bytes:
    """UTF-8 bytes of the canonical state; the native core must match byte for byte."""
    return canonical_json(canonical_state(world)).encode("ascii")


def state_hash(world: World) -> str:
    """Lowercase hex SHA-256 of the canonical state bytes."""
    return hashlib.sha256(state_bytes(world)).hexdigest()


def chain_start(scenario_hash: str, seeds: tuple[int, int, int, int]) -> str:
    """Initial chain digest: SHA-256 of the scenario hash, newline, and seeds."""
    payload = scenario_hash + "\n" + ",".join(str(int(seed)) for seed in seeds)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def chain_next(previous: str, tick_hash: str) -> str:
    """Chain step: SHA-256 of the previous digest followed by the tick state hash."""
    return hashlib.sha256((previous + tick_hash).encode("ascii")).hexdigest()


__all__ = [
    "canonical_json",
    "canonical_state",
    "chain_next",
    "chain_start",
    "state_bytes",
    "state_hash",
]
