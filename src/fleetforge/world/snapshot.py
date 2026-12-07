"""Deep snapshot and restore of the world (docs/07 section 4)."""

from __future__ import annotations

import copy
from typing import Any

from fleetforge.scenario.layouts import DEFAULT_LAYOUT, LayoutSpec
from fleetforge.world.state import Amr, Belt, Box, Claw, Counters, Overlays, World


def snapshot_world(world: World) -> World:
    """Return a deep, fully independent copy of the world."""
    return copy.deepcopy(world)


def restore_world(snapshot: World) -> World:
    """Return a deep copy of a snapshot, safe to mutate."""
    return copy.deepcopy(snapshot)


def to_dict(world: World) -> dict[str, Any]:
    """Plain dictionary form used inside simulator snapshots."""
    return copy.deepcopy(_as_mapping(world))


def from_dict(data: dict[str, Any], layout: LayoutSpec | None = None) -> World:
    """Rebuild a world from :func:`to_dict` output on the given layout."""
    return World(
        tick=int(data["tick"]),
        counters=Counters(**{key: int(value) for key, value in data["counters"].items()}),
        infeed=[int(value) for value in data["infeed"]],
        belt_a=_belt_from(data["belt_a"]),
        belt_b=_belt_from(data["belt_b"]),
        claw=Claw(
            phase=int(data["claw"]["phase"]),
            timer=int(data["claw"]["timer"]),
            held_box=int(data["claw"]["held_box"]),
        ),
        staging=[int(value) for value in data["staging"]],
        amrs=[
            Amr(x=int(amr["x"]), y=int(amr["y"]), carrying=int(amr["carrying"]))
            for amr in data["amrs"]
        ],
        boxes=[
            Box(
                id=int(box["id"]),
                status=int(box["status"]),
                processed=int(box["processed"]),
                arrival_tick=int(box["arrival_tick"]),
                delivered_tick=int(box["delivered_tick"]),
            )
            for box in data["boxes"]
        ],
        overlays=Overlays(**{key: int(value) for key, value in data["overlays"].items()}),
        active_events=[int(value) for value in data["active_events"]],
        layout=layout or DEFAULT_LAYOUT,
    )


def _belt_from(data: dict[str, Any]) -> Belt:
    return Belt(
        slots=[int(value) for value in data["slots"]],
        progress=int(data["progress"]),
        speed=int(data["speed"]),
    )


def _as_mapping(world: World) -> dict[str, Any]:
    return {
        "tick": world.tick,
        "counters": world.counters.as_dict(),
        "infeed": list(world.infeed),
        "belt_a": {
            "slots": list(world.belt_a.slots),
            "progress": world.belt_a.progress,
            "speed": world.belt_a.speed,
        },
        "belt_b": {
            "slots": list(world.belt_b.slots),
            "progress": world.belt_b.progress,
            "speed": world.belt_b.speed,
        },
        "claw": {
            "phase": world.claw.phase,
            "timer": world.claw.timer,
            "held_box": world.claw.held_box,
        },
        "staging": list(world.staging),
        "amrs": [{"x": amr.x, "y": amr.y, "carrying": amr.carrying} for amr in world.amrs],
        "boxes": [
            {
                "id": box.id,
                "status": box.status,
                "processed": box.processed,
                "arrival_tick": box.arrival_tick,
                "delivered_tick": box.delivered_tick,
            }
            for box in world.boxes
        ],
        "overlays": {
            "grasp_fail": world.overlays.grasp_fail,
            "payload_drop": world.overlays.payload_drop,
            "amr_unavail": world.overlays.amr_unavail,
            "demand_mult": world.overlays.demand_mult,
            "sensor_mask": world.overlays.sensor_mask,
        },
        "active_events": list(world.active_events),
    }


__all__ = ["from_dict", "restore_world", "snapshot_world", "to_dict"]
