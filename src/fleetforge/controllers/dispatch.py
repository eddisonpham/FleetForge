"""The dispatch controller: one post per robot, spares on their bay (docs/08).

A post is a pick-and-drop pair a robot works: a supply lane (infeed pickup to belt load cell) or a
takeaway post (staging pickup to offload pad). ``dispatch`` gives post ``k`` to agent ``k`` and
gives every robot above the post count its start bay, so a robot either works a station or waits
out of the way. A plant that wants more robots working must declare more posts: an extra staging
pickup cell, an extra offload pad or a load cell on another line. That is why the plants now carry
two takeaway posts and a load cell on every line.

Two behaviours keep the floor moving when it is crowded:

* a robot queued one cell from a busy station waits there, because a full belt slot is busy and
  not jammed; stepping aside from that spot is what used to send robots into corridors;
* a robot blocked anywhere else steps aside after three ticks, so no jam can last, and it returns
  to its post when the way clears.

All decisions read the observation, the action mask, the static map and the fleet size, so the
controller stays deterministic and never touches world state (docs/07, invariant P1).
"""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.allocation import SUPPLY, Station, post_of, stations
from fleetforge.controllers.base import Cell, Controller, StaticMap, sidestep
from fleetforge.controllers.pathfinding import (
    MOVE_ORDER,
    distance_field,
    field_to,
    manhattan,
)

BREAK_AFTER = 3
# Ticks a robot may queue one cell from a busy station before it steps aside. A belt load cell
# whose slot is full is busy, not jammed, so this fuse is longer than the stall breaker.
QUEUE_TICKS = 6
# An empty robot waiting for a station that another robot holds yields at once: a carrier has the
# right of way, and two empty robots waiting on each other is how a two-cell post deadlocks.
EMPTY_QUEUE_TICKS = 6
# Ticks a robot commits to a detour. Switching back to the short route on the next tick is how a
# robot walked up and down one cell forever instead of around the robot in its way.
DETOUR_TICKS = 25
# Ticks of the travel window a supplier owns. The pick cells of a plant share one narrow pocket,
# so suppliers that all travel at once meet head-on and neither can pass. They take the pocket in
# turn instead, and the one off window waits on its bay.
SUPPLY_WINDOW = 40


class Dispatch(Controller):
    """Post owner per agent index; a spare crew waits on its bay instead of a station cell."""

    id = "dispatch"
    source = "heuristic"

    def __init__(self, agent_id: str, static_map: StaticMap, seed: int) -> None:
        super().__init__(agent_id, static_map, seed)
        self.stuck = 0
        self.queued = 0
        self.home: tuple[int, int] | None = None
        self.station: Station | None = None
        self.own_cells: frozenset[Cell] = frozenset()
        self.foreign: frozenset[Cell] = frozenset()
        self.fields: dict[Cell, dict[Cell, int]] = {}
        self.tick = 0
        self.detour_until = 0

    def reset(self) -> None:
        """Forget the episode-local counters and the latched post."""
        super().reset()
        self.stuck = 0
        self.queued = 0
        self.home = None
        self.station = None
        self.fields = {}

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id == "claw_0":
            return self._claw_action(mask)
        self.tick = tick
        position = (obs[1], obs[2])
        if self.home is None:
            self.home = position
        if obs[4] == 1:
            return 0
        post = self._post()
        if obs[3]:
            return self._carrying_action(obs[3], position, mask)
        if mask[AMR_PICK] and self._may_pick(post, obs):
            self.station = post
            self.stuck = 0
            self.queued = 0
            return AMR_PICK
        if mask[AMR_PICK]:
            # Two takers share one staging queue, and the tick order always lets the first one
            # take the box. They take turns instead, so both posts stay in work.
            self.stuck = 0
            self.queued = 0
            return 0
        if post is None or not self._may_travel(post, tick, position):
            return self._rest(position, mask)
        self.station = post
        self.queued = 0
        return self._approach(
            self.static_map.goal_cell(post.pickup), position, mask, EMPTY_QUEUE_TICKS, avoid=True
        )

    def _pool(self) -> tuple[Station, ...]:
        """Every post of this floor."""
        return stations(self.static_map)

    def _may_travel(self, post: Station, tick: int, position: tuple[int, int]) -> bool:
        """Suppliers take turns on the shared approach and finish the trip they started.

        Only the departure from the start bay waits for the window, so a robot never turns back
        in the middle of the pocket, and a robot that is already on its platform keeps working.
        """
        lanes = len(self.static_map.supply)
        if post.kind != SUPPLY or lanes <= 1:
            return True
        if self.home is None or position != self.home:
            return True
        return (tick // SUPPLY_WINDOW) % lanes == self._lane_of(post)

    def _may_pick(self, post: Station | None, obs: list[int]) -> bool:
        """Takeaway posts share one staging queue, so the takers take turns.

        The agents resolve in index order, so the first taker always reached a queued product
        first and the second taker never worked at all: both posts and both pads stayed half
        used. The deliveries so far decide whose turn it is, and a full staging queue releases
        both takers so the claw never waits.
        """
        if post is None:
            return True
        lanes = len(self.static_map.supply)
        if post.kind == SUPPLY:
            # Suppliers share one infeed queue, and the lowest index would take every box.
            return lanes <= 1 or self.tick % lanes == self._lane_of(post)
        takers = len(self.static_map.staging) or 1
        if takers == 1 or obs[16] >= 2:
            return True
        return obs[19] % takers == self._take_index(post)

    def _lane_of(self, post: Station) -> int:
        """Which supply lane this post serves, in line order."""
        supply = self.static_map.supply
        return supply.index(post.drop) if post.drop in supply else 0

    def _take_index(self, post: Station) -> int:
        """Which takeaway post this is, in staging pickup order."""
        staging = self.static_map.staging
        return staging.index(post.pickup) if post.pickup in staging else 0

    def _post(self) -> Station | None:
        """The post this agent works, or ``None`` for the spare crew."""
        pool = self._pool()
        slot = post_of(self.agent_index, len(pool))
        return None if slot is None else pool[slot]

    def _carrying_action(self, carrying: int, position: tuple[int, int], mask: list[bool]) -> int:
        """Deliver the box to the drop side of the post this trip belongs to."""
        own_drop = self.station is None or position == self.static_map.goal_cell(self.station.drop)
        if mask[AMR_DROP] and own_drop:
            self.station = None
            self.stuck = 0
            self.queued = 0
            return AMR_DROP
        goal = self.static_map.goal_cell(self._drop_goal(carrying, position))
        return self._approach(goal, position, mask, avoid=False)

    def _drop_goal(self, carrying: int, position: tuple[int, int]) -> str:
        """Where this box belongs: a belt load cell if raw, an offload pad if a product.

        The goal follows the box, not the post, so a robot that ends up carrying a box it did not
        expect can never strand it (docs/08 section 3).
        """
        if carrying == 2:
            # Drop on this post's own pad, so two takers never queue for one cell.
            if self.station is not None:
                return self.station.drop
            return self.pad_goal(position)
        if self.station is not None and self.station.kind == SUPPLY:
            return self.station.drop
        return self.nearest_supply(position)

    def _rest(self, position: tuple[int, int], mask: list[bool]) -> int:
        """Wait on the start bay, out of the station cells and off the working routes."""
        self.station = None
        bay = self.home or position
        if position == bay:
            self.stuck = 0
            self.queued = 0
            return 0
        return self._approach(bay, position, mask, avoid=True)

    def _foreign_cells(self) -> frozenset[Cell]:
        """Station cells of the other posts. A robot avoids stopping on them.

        Trespassing is what locked two takers: one waited on the other's pickup cell on its way
        past, and each then wanted the cell the other held. Preferring a step that is not another
        post's platform keeps the crew off those cells without cutting off lanes that must be
        crossed.
        """
        if self.own_cells:
            return self.foreign
        post = self._post()
        mine: set[Cell] = set()
        if post is not None:
            mine = {self.static_map.goal_cell(post.pickup), self.static_map.goal_cell(post.drop)}
        every = {self.static_map.goal_cell(station.pickup) for station in self._pool()}
        every |= {self.static_map.goal_cell(station.drop) for station in self._pool()}
        self.own_cells = frozenset(mine)
        self.foreign = frozenset(every - mine)
        return self.foreign

    def _detour_field(self, cell: Cell) -> dict[Cell, int]:
        """A longer route off another post's platform, for when the short one is blocked."""
        field = self.fields.get(cell)
        if field is None:
            field = distance_field(cell, self.static_map.standable - self._foreign_cells())
            self.fields[cell] = field
        return field

    def _step(self, field: dict[Cell, int], position: Cell, mask: list[bool], avoid: bool) -> int:
        """First legal step that shortens the route, preferring a cell that is not a platform."""
        current = field.get(position)
        if current is None or current == 0:
            return 0
        fallback = 0
        for code, (dx, dy) in enumerate(MOVE_ORDER, start=1):
            target = (position[0] + dx, position[1] + dy)
            if field.get(target) == current - 1 and mask[code]:
                if not avoid or target not in self._foreign_cells():
                    return code
                fallback = fallback or code
        return fallback

    def _approach(
        self,
        cell: tuple[int, int],
        position: tuple[int, int],
        mask: list[bool],
        fuse: int = QUEUE_TICKS,
        avoid: bool = True,
    ) -> int:
        """Step toward a cell, queue when close, step aside only when blocked too long."""
        if self.tick < self.detour_until:
            detour = self._step(self._detour_field(cell), position, mask, avoid)
            if detour:
                self.stuck = 0
                self.queued = 0
                return detour
            self.detour_until = 0
        action = self._step(field_to(cell, self.static_map.standable), position, mask, avoid)
        if action:
            self.stuck = 0
            self.queued = 0
            return action
        near = manhattan(position, cell) <= 1
        self.queued = self.queued + 1 if near else 0
        if near and self.queued <= fuse:
            self.stuck = 0
            return 0  # queued behind another robot: waiting is the job
        self.detour_until = self.tick + DETOUR_TICKS
        detour = self._step(self._detour_field(cell), position, mask, avoid)
        if detour:
            self.stuck = 0
            return detour
        self.stuck += 1
        if self.stuck < BREAK_AFTER:
            return 0
        self.stuck = 0
        self.queued = 0
        return sidestep(mask, self.agent_index)


__all__ = ["Dispatch"]
