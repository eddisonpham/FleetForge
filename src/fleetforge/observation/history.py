"""Remote-state history for delayed observations (docs/05 section 4.4, decision D-003)."""

from __future__ import annotations

from dataclasses import dataclass, field

from fleetforge.catalogue.entities import STAGING_CAPACITY
from fleetforge.world.state import World

HISTORY_DEPTH = 4
DELAY_TICKS = 3

SNAP_INFEED = 0
SNAP_BELT_COUNT = 1
SNAP_BELT_END_COUNT = 2
SNAP_CLAW_PHASE = 3
SNAP_STAGING = 4
SNAP_BELT_END_OCCUPIED = 5
SNAP_BELT_ENTRY_FREE = 6
SNAP_DELIVERED = 7
SNAP_AMR0_X = 8
SNAP_AMR0_Y = 9
SNAP_AMR0_CARRYING = 10
SNAP_AMR1_X = 11
SNAP_AMR1_Y = 12
SNAP_AMR1_CARRYING = 13
SNAP_STAGING_FREE = 14
SNAPSHOT_LENGTH = 15


def remote_snapshot(world: World) -> tuple[int, ...]:
    """Raw remote field values of the world at one tick.

    ``belt_count`` is every box on every line; ``belt_end_count`` is the last line alone, and
    ``belt_end_occupied`` reports its claw pick slot. A layout with any number of lines therefore
    still fills the same fixed snapshot.
    """
    counts = world.belt_counts()
    carrying = []
    for amr in world.amrs:
        if amr.carrying < 0:
            carrying.append(0)
        else:
            carrying.append(2 if world.boxes[amr.carrying].processed else 1)
    output = world.output_belt()
    end_occupied = 1 if output.slots[world.layout.claw_pick_slot()] >= 0 else 0
    entry_free = 1 if world.supply_belt().slots[0] == -1 else 0
    return (
        world.infeed_count(),
        sum(counts),
        counts[-1],
        world.claw.phase,
        len(world.staging),
        end_occupied,
        entry_free,
        world.counters.delivered,
        world.amrs[0].x,
        world.amrs[0].y,
        carrying[0],
        world.amrs[1].x,
        world.amrs[1].y,
        carrying[1],
        1 if len(world.staging) < STAGING_CAPACITY else 0,
    )


@dataclass(slots=True)
class History:
    """Ring of the last four remote snapshots, keyed by tick."""

    entries: list[tuple[int, tuple[int, ...]]] = field(default_factory=list)

    def push(self, tick: int, snapshot: tuple[int, ...]) -> None:
        self.entries.append((int(tick), tuple(int(value) for value in snapshot)))
        while len(self.entries) > HISTORY_DEPTH:
            self.entries.pop(0)

    def at(self, tick: int) -> tuple[int, ...]:
        """Snapshot for ``tick``; the oldest entry when that tick predates the buffer."""
        for entry_tick, snapshot in self.entries:
            if entry_tick == tick:
                return snapshot
        return self.entries[0][1]

    def delayed(self, tick: int) -> tuple[int, ...]:
        """Remote snapshot for ``tick - 3``, clamped to the initial world before tick 3."""
        return self.at(max(tick - DELAY_TICKS, 0))

    def copy(self) -> History:
        return History(entries=list(self.entries))

    def as_rows(self) -> list[list[int]]:
        return [[tick, *snapshot] for tick, snapshot in self.entries]


def history_from_rows(rows: list[list[int]]) -> History:
    history = History()
    for row in rows:
        history.push(int(row[0]), tuple(int(value) for value in row[1:]))
    return history


__all__ = [
    "DELAY_TICKS",
    "HISTORY_DEPTH",
    "SNAPSHOT_LENGTH",
    "SNAP_AMR0_CARRYING",
    "SNAP_AMR0_X",
    "SNAP_AMR0_Y",
    "SNAP_AMR1_CARRYING",
    "SNAP_AMR1_X",
    "SNAP_AMR1_Y",
    "SNAP_BELT_COUNT",
    "SNAP_BELT_END_COUNT",
    "SNAP_BELT_END_OCCUPIED",
    "SNAP_BELT_ENTRY_FREE",
    "SNAP_CLAW_PHASE",
    "SNAP_DELIVERED",
    "SNAP_INFEED",
    "SNAP_STAGING",
    "SNAP_STAGING_FREE",
    "History",
    "history_from_rows",
    "remote_snapshot",
]
