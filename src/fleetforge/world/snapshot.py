"""Deep snapshot and restore of the world (docs/07 section 4)."""

from __future__ import annotations

import copy
from typing import Any

from fleetforge.scenario.layouts import DEFAULT_LAYOUT, LayoutSpec
from fleetforge.world.state import (
    Amr,
    Belt,
    Box,
    Claw,
    Counters,
    Overlays,
    Processor,
    Van,
    World,
)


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
    """Rebuild a world from :func:`to_dict` output on the given layout.

    A snapshot written before spawn points and multiple claws existed has one ``infeed`` list and
    one ``claw`` record; both forms load, so an old episode still replays.
    """
    infeed_buffers = data.get("infeeds")
    if infeed_buffers is None:
        infeed_buffers = [data.get("infeed", [])]
    claws = data.get("claws")
    if claws is None:
        claws = [data.get("claw", {"phase": 0, "timer": 0, "held_box": -1})]
    return World(
        tick=int(data["tick"]),
        counters=Counters(**{key: int(value) for key, value in data["counters"].items()}),
        belts=[_belt_from(row) for row in data["belts"]],
        staging=[int(value) for value in data["staging"]],
        assembler=[int(value) for value in data["assembler"]],
        van=Van(
            phase=int(data["van"]["phase"]),
            timer=int(data["van"]["timer"]),
            load=int(data["van"]["load"]),
        ),
        amrs=[
            Amr(x=int(amr["x"]), y=int(amr["y"]), carrying=int(amr["carrying"]))
            for amr in data["amrs"]
        ],
        boxes=[
            Box(
                id=int(box["id"]),
                status=int(box["status"]),
                material=int(box["material"]),
                processed=int(box["processed"]),
                arrival_tick=int(box["arrival_tick"]),
                delivered_tick=int(box["delivered_tick"]),
                shipped_tick=int(box["shipped_tick"]),
            )
            for box in data["boxes"]
        ],
        overlays=Overlays(
            **{
                key: int(value)
                for key, value in data["overlays"].items()
                if key in Overlays.__dataclass_fields__
            }
        ),
        active_events=[int(value) for value in data["active_events"]],
        layout=layout or DEFAULT_LAYOUT,
        infeed_buffers=[[int(value) for value in queue] for queue in infeed_buffers],
        claws=[
            Claw(
                phase=int(claw["phase"]),
                timer=int(claw["timer"]),
                held_box=int(claw["held_box"]),
            )
            for claw in claws
        ],
        processors=[
            Processor(
                id=str(row["id"]),
                belt=int(row["belt"]),
                cell=(int(row["cell"][0]), int(row["cell"][1])),
                ticks=int(row["ticks"]),
                box=int(row["box"]),
                timer=int(row["timer"]),
                broken=bool(row["broken"]),
            )
            for row in data.get("processors", [])
        ],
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
        "infeeds": [list(queue) for queue in world.infeed_buffers],
        "belts": [
            {
                "slots": list(belt.slots),
                "progress": belt.progress,
                "speed": belt.speed,
            }
            for belt in world.belts
        ],
        "claws": [
            {"phase": claw.phase, "timer": claw.timer, "held_box": claw.held_box}
            for claw in world.claws
        ],
        "processors": [
            {
                "id": processor.id,
                "belt": processor.belt,
                "cell": list(processor.cell),
                "ticks": processor.ticks,
                "box": processor.box,
                "timer": processor.timer,
                "broken": processor.broken,
            }
            for processor in world.processors
        ],
        "staging": list(world.staging),
        "assembler": list(world.assembler),
        "van": {
            "phase": world.van.phase,
            "timer": world.van.timer,
            "load": world.van.load,
        },
        "amrs": [{"x": amr.x, "y": amr.y, "carrying": amr.carrying} for amr in world.amrs],
        "boxes": [
            {
                "id": box.id,
                "status": box.status,
                "material": box.material,
                "processed": box.processed,
                "arrival_tick": box.arrival_tick,
                "delivered_tick": box.delivered_tick,
                "shipped_tick": box.shipped_tick,
            }
            for box in world.boxes
        ],
        "overlays": {
            "grasp_fail": world.overlays.grasp_fail,
            "payload_drop": world.overlays.payload_drop,
            "amr_unavail": world.overlays.amr_unavail,
            "demand_mult": world.overlays.demand_mult,
            "sensor_mask": world.overlays.sensor_mask,
            "machine_mask": world.overlays.machine_mask,
        },
        "active_events": list(world.active_events),
    }


__all__ = ["from_dict", "restore_world", "snapshot_world", "to_dict"]
