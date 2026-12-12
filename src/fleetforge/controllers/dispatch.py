"""The dispatch controller: fixed roles per AMR with deadlock breaking (docs/08).

A plant has one infeed cell, one load cell per conveyor line, two staging slots and one shelf
drop, so ``load cells`` AMRs can supply in parallel and one takes. ``dispatch`` assigns those
roles by agent index and keeps every other AMR parked at its start, instead of sending the whole
fleet at one cell.

Two behaviours keep the floor moving when it is crowded:

* a carrier that cannot drop waits three ticks at the drop cell, then steps aside so the cell
  is usable again, and returns when the slot frees;
* an empty AMR that cannot advance steps aside the same way rather than blocking the only
  approach.

All decisions read the observation and the action mask only, and the sidestep order is fixed,
so the controller is deterministic (docs/07).
"""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.base import Controller, StaticMap, sidestep

SUPPLY_ROLE = 0
TAKE_ROLE = 1
PARK_ROLE = 2
BREAK_AFTER = 3
# The staging cell, its pickup cell and the shelf drop form a single corridor in every plant,
# so a second taker only blocks the first. One taker keeps the chain moving.


class Dispatch(Controller):
    """One supplier, one taker, everyone else parked; sidesteps out of deadlocks."""

    id = "dispatch"
    source = "heuristic"

    def __init__(self, agent_id: str, static_map: StaticMap, seed: int) -> None:
        super().__init__(agent_id, static_map, seed)
        self.stuck = 0
        self.home: tuple[int, int] | None = None

    def reset(self) -> None:
        """Forget the episode-local counters."""
        self.stuck = 0
        self.home = None

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id == "claw_0":
            return self._claw_action(mask)
        position = (obs[1], obs[2])
        if self.home is None:
            self.home = position
        if obs[4] == 1:
            return 0
        carrying = obs[3]
        role = self._role()
        if carrying and mask[AMR_DROP]:
            self.stuck = 0
            return AMR_DROP
        if not carrying and mask[AMR_PICK] and self._owns_pickup(role, position):
            self.stuck = 0
            return AMR_PICK
        if not carrying and role == PARK_ROLE:
            # A parked AMR never wanders: it holds its start cell and leaves the stations free.
            self.stuck = 0
            return 0
        goal = self._goal(carrying, role)
        action = 0 if goal is None else self.static_map.step_toward(goal, position, mask)
        if action:
            self.stuck = 0
            return action
        if goal is not None and not carrying and position == self.static_map.goal_cell(goal):
            return 0  # parked on the pickup cell, waiting for stock
        self.stuck += 1
        if self.stuck < BREAK_AFTER:
            return 0
        self.stuck = 0
        return sidestep(mask)

    def _goal(self, carrying: int, role: int) -> str | None:
        """Where this AMR should be, given what it carries and the role it owns."""
        if carrying == 1:
            return self._supply_goal()
        if carrying == 2:
            return "shelf_drop"
        if role == SUPPLY_ROLE:
            return self.static_map.lanes[self.agent_index][0]
        if role == TAKE_ROLE:
            return "staging_pick"
        return None

    def _supply_goal(self) -> str:
        """The load cell of this AMR's lane, or the nearest one for a spare carrier."""
        lanes = self.static_map.lanes
        if self.agent_index < len(lanes):
            return lanes[self.agent_index][1]
        return self.nearest_supply(self.home or (0, 0))

    def _owns_pickup(self, role: int, position: tuple[int, int]) -> bool:
        """True when this role may pick at the cell it stands on."""
        if role == SUPPLY_ROLE:
            pickup = self.static_map.lanes[self.agent_index][0]
            return position == self.static_map.goal_cell(pickup)
        if role == TAKE_ROLE:
            return position == self.static_map.goal_cell("staging_pick")
        return False

    def _taker_index(self) -> int:
        """The AMR that takes products to the shelf.

        A plant always needs one taker: a floor with two AMRs and two lanes works one lane and
        keeps the other robot on takeaway, instead of filling staging with products that no one
        carries to the shelf. Larger fleets supply every lane and keep the next robot taking.
        """
        lanes = len(self.static_map.lanes)
        fleet = max(self.fleet_size, 1)
        return fleet - 1 if fleet <= lanes else lanes

    def _role(self) -> int:
        index = self.agent_index
        taker = self._taker_index()
        if index == taker:
            return TAKE_ROLE
        if index < taker:
            return SUPPLY_ROLE
        return PARK_ROLE


__all__ = ["Dispatch"]
