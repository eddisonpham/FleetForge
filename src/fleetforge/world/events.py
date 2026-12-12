"""Event records: generated, scripted and human disruptions (docs/06 section 3)."""

from __future__ import annotations

import json
from dataclasses import dataclass

from fleetforge.catalogue.entities import (
    EVENT_TYPE_FAMILY,
    EVENT_TYPE_NAMES,
)
from fleetforge.catalogue.targets import TargetSpace

SOURCE_GENERATOR = "generator"
SOURCE_SCRIPTED = "scripted"
SOURCE_HUMAN = "human"
HUMAN_EVENT_ID_BASE = 10000


@dataclass(frozen=True, slots=True)
class Event:
    """One disruption. ``end`` is the first tick on which it is inactive."""

    event_id: int
    type: int
    target: int
    onset: int
    end: int
    severity: int
    source: str = SOURCE_GENERATOR
    agents: int = 0

    @property
    def duration(self) -> int:
        return self.end - self.onset

    @property
    def type_name(self) -> str:
        return EVENT_TYPE_NAMES[self.type]

    @property
    def family(self) -> str:
        return EVENT_TYPE_FAMILY[self.type]

    def target_name(self, space: TargetSpace) -> str:
        """Name of the target in the layout's target space (docs/06 section 3)."""
        return space.name(self.target)

    @property
    def params(self) -> str:
        """Compact JSON parameters; sensor dropout carries its agent bitmask."""
        if self.type == 6:
            return json.dumps({"agents": self.agents}, separators=(",", ":"))
        return "{}"

    @property
    def recovery(self) -> str:
        return "auto"

    def active_on(self, tick: int) -> bool:
        return self.onset <= tick < self.end

    def as_row(self, space: TargetSpace) -> dict[str, object]:
        """Row shape of docs/07 section 5.4, with names from the layout's target space."""
        return {
            "event_id": self.event_id,
            "type": self.type_name,
            "family": EVENT_TYPE_FAMILY[self.type],
            "target": self.target_name(space),
            "target_index": self.target,
            "onset": self.onset,
            "end": self.end,
            "duration": self.duration,
            "severity": self.severity,
            "params": self.params,
            "source": self.source,
            "recovery": self.recovery,
        }


def family_of(event_type: int) -> str:
    """Family name of an event type."""
    return EVENT_TYPE_FAMILY[event_type]


__all__ = [
    "Event",
    "HUMAN_EVENT_ID_BASE",
    "SOURCE_GENERATOR",
    "SOURCE_HUMAN",
    "SOURCE_SCRIPTED",
    "family_of",
]
