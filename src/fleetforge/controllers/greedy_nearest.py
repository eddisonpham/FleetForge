"""The greedy_nearest controller: both AMRs take the nearest pickup job (docs/08)."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.base import WORK_CELLS, Controller, StaticMap
from fleetforge.controllers.pathfinding import manhattan

INFEED_GOAL = "infeed_pick"
STAGING_GOAL = "staging_pick"


class GreedyNearest(Controller):
    """Distance-ranked pickup choice with remembered remote counts."""

    id = "greedy_nearest"
    source = "heuristic"

    def __init__(self, agent_id: str, static_map: StaticMap, seed: int) -> None:
        super().__init__(agent_id, static_map, seed)
        self.remembered = {INFEED_GOAL: 0, STAGING_GOAL: 0}

    def reset(self) -> None:
        super().reset()
        self.remembered = {INFEED_GOAL: 0, STAGING_GOAL: 0}

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id == "claw_0":
            return self._claw_action(mask)
        position = (obs[1], obs[2])
        carrying = obs[3]
        if not carrying and self.agent_index >= WORK_CELLS:
            self.stalled = 0
            return 0  # a single-station plant has no work for a third AMR
        if carrying:
            goal = "belt_load" if carrying == 1 else "shelf_drop"
            if mask[AMR_DROP]:
                self.stalled = 0
                return AMR_DROP
            return self.advance(goal, position, mask, carrying)
        if mask[AMR_PICK]:
            self.stalled = 0
            return AMR_PICK
        self._update_memory(obs)
        goal = self.choose_goal(position, obs)
        return self.advance(goal, position, mask, carrying)

    def _update_memory(self, obs: list[int]) -> None:
        if obs[12] >= 0:
            self.remembered[INFEED_GOAL] = obs[12]
        if obs[16] >= 0:
            self.remembered[STAGING_GOAL] = obs[16]

    def choose_goal(self, position: tuple[int, int], obs: list[int]) -> str:
        """Rank both pickups: stock first, then distance, staging on a tie.

        Both goals are always candidates. Excluding an empty pickup sent every AMR at the
        same loaded one, and with a one-cell hand-off approach the second AMR then blocked
        the first against the belt entry: the crew stalls at zero deliveries.
        """
        candidates = [INFEED_GOAL, STAGING_GOAL]
        ranked = sorted(
            candidates,
            key=lambda goal: (
                0 if self.remembered[goal] > 0 else 1,
                manhattan(position, self._goal_cell(goal)),
                0 if goal == STAGING_GOAL else 1,
            ),
        )
        chosen = ranked[0]
        if obs[11] == 0:
            peer = (obs[9], obs[10])
            if manhattan(peer, self._goal_cell(chosen)) < manhattan(
                position, self._goal_cell(chosen)
            ):
                chosen = ranked[1]
        return chosen

    def _goal_cell(self, goal: str) -> tuple[int, int]:
        """The goal cell of the layout being simulated, never a default-layout constant."""
        return self.static_map.goal_cell(goal)


__all__ = ["GreedyNearest"]
