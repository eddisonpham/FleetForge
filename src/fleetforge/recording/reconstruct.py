"""Rebuild core objects from recorded rows (docs/07 section 7)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from fleetforge.catalogue.entities import EVENT_TYPE_NAMES, TARGET_NAMES
from fleetforge.world.canonical import canonical_json, canonical_state
from fleetforge.world.events import Event
from fleetforge.world.state import World


def events_from_rows(rows: list[dict[str, Any]]) -> list[Event]:
    """Rebuild the schedule from the recorded event table."""
    events = []
    for row in rows:
        params = json.loads(row["params"]) if row["params"] else {}
        events.append(
            Event(
                event_id=int(row["event_id"]),
                type=EVENT_TYPE_NAMES.index(row["type"]),
                target=TARGET_NAMES.index(row["target"]),
                onset=int(row["onset"]),
                end=int(row["end"]),
                severity=int(row["severity"]),
                source=str(row["source"]),
                agents=int(params.get("agents", 0)),
            )
        )
    return events


def physical_hash(world: World, events: list[Event]) -> str:
    """Hash of canonical state with observation-only effects neutralised (decision D-007)."""
    state = canonical_state(world)
    state["overlays"]["sensor_mask"] = 0
    sensor_ids = {event.event_id for event in events if event.type == 6}
    state["active_events"] = [value for value in state["active_events"] if value not in sensor_ids]
    return hashlib.sha256(canonical_json(state).encode("ascii")).hexdigest()


__all__ = ["events_from_rows", "physical_hash"]
