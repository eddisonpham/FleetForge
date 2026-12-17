"""The pibt controller: cooperative post work for simultaneous-resolution floors (docs/08).

Adapted from PIBT (priority inheritance with backtracking): on a floor with
``amr_resolution: "simultaneous"`` the action mask ignores other AMRs and the world resolves
every move as one joint step. Contested cells go to a carrier first, then to a rotating turn.
This controller therefore never needs detours or sidesteps: it asks for the next cell on its
shortest path and lets the joint step settle conflicts. When a move is refused (or masked on a
sequential floor), it remembers the cell that blocked it for a short time and routes around it.
"""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK, MOVE_DELTAS
from fleetforge.controllers.allocation import SUPPLY, post_for
from fleetforge.controllers.base import Cell, Controller
from fleetforge.controllers.pathfinding import MOVE_ORDER, distance_field, next_move

# Ticks a robot avoids a cell that refused its move. Long enough to route around a waiting
# robot, short enough to return to the short path once the cell clears.
AVOID_TICKS = 60


class Pibt(Controller):
    """Post roster with pure goal-directed steps; the joint resolver settles conflicts."""

    id = "pibt"
    source = "heuristic"

    def __init__(self, agent_id: str, static_map: object, seed: int) -> None:
        super().__init__(agent_id, static_map, seed)  # type: ignore[arg-type]
        self.last_pos: Cell | None = None
        self.last_action = 0
        self.avoid: dict[Cell, int] = {}

    def reset(self) -> None:
        """Forget the episode-local avoidance memory."""
        super().reset()
        self.last_pos = None
        self.last_action = 0
        self.avoid = {}

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id.startswith("claw_"):
            return self._claw_action(mask)
        if obs[4] == 1:
            return 0
        position = (obs[1], obs[2])
        if (
            self.last_pos is not None
            and self.last_action in MOVE_DELTAS
            and position == self.last_pos
        ):
            dx, dy = MOVE_DELTAS[self.last_action]
            self.avoid[(position[0] + dx, position[1] + dy)] = tick + AVOID_TICKS
        self.avoid = {cell: until for cell, until in self.avoid.items() if until > tick}
        self.last_pos = position
        action = self._decide(obs, mask, position, tick)
        self.last_action = action
        return action

    def _decide(self, obs: list[int], mask: list[bool], position: Cell, tick: int) -> int:
        carrying = obs[3]
        post = post_for(self.static_map, self.agent_index)
        if not carrying:
            own_pick = post is None or position == self.static_map.goal_cell(post.pickup)
            if mask[AMR_PICK] and own_pick:
                return AMR_PICK
            if post is None:
                return self._rest(position, mask, tick)
            return self._move(post.pickup, position, mask, tick)
        if mask[AMR_DROP]:
            return AMR_DROP
        if carrying == 2:
            goal = post.drop if post is not None else self.pad_goal(position)
            return self._move(goal, position, mask, tick)
        if post is not None and post.kind == SUPPLY:
            return self._move(post.drop, position, mask, tick)
        return self._move(self.nearest_supply(position), position, mask, tick)

    def _rest(self, position: Cell, mask: list[bool], tick: int) -> int:
        """Wait on the start bay, out of the station cells and off the working routes."""
        home = f"start_{self.agent_index}"
        if home in self.static_map.goals:
            return self._move(home, position, mask, tick)
        return 0

    def _move(self, goal: str, position: Cell, mask: list[bool], tick: int) -> int:
        """First mask-true step that shortens the route, routing around recently blocked cells."""
        field = self.static_map.field(goal)
        current = field.get(position)
        if current is None or current == 0:
            return 0
        if self.avoid:
            alt = distance_field(
                self.static_map.goal_cell(goal), self.static_map.standable - set(self.avoid)
            )
            if position in alt and alt[position] > 0:
                action = next_move(alt, position, mask)
                if action:
                    return action
        action = next_move(field, position, mask)
        if action:
            return action
        for dx, dy in MOVE_ORDER:
            target = (position[0] + dx, position[1] + dy)
            if field.get(target) == current - 1:
                self.avoid[target] = tick + AVOID_TICKS
                break
        return 0


__all__ = ["AVOID_TICKS", "Pibt"]
