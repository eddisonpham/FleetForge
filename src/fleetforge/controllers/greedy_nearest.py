"""The greedy_nearest controller: both AMRs take the nearest pickup job (docs/08)."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.base import Controller, StaticMap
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
        self.remembered = {INFEED_GOAL: 0, STAGING_GOAL: 0}

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id == "claw_0":
            return self._claw_action(mask)
        position = (obs[1], obs[2])
        carrying = obs[3]
        if carrying:
            goal = "belt_load" if carrying == 1 else "shelf_drop"
            if mask[AMR_DROP]:
                return AMR_DROP
            return self.static_map.step_toward(goal, position, mask)
        if mask[AMR_PICK]:
            return AMR_PICK
        self._update_memory(obs)
        goal = self.choose_goal(position, obs)
        return self.static_map.step_toward(goal, position, mask)

    def _update_memory(self, obs: list[int]) -> None:
        if obs[12] >= 0:
            self.remembered[INFEED_GOAL] = obs[12]
        if obs[16] >= 0:
            self.remembered[STAGING_GOAL] = obs[16]

    def choose_goal(self, position: tuple[int, int], obs: list[int]) -> str:
        candidates = [goal for goal in (INFEED_GOAL, STAGING_GOAL) if self.remembered[goal] > 0]
        if not candidates:
            return INFEED_GOAL
        ranked = sorted(
            candidates,
            key=lambda goal: (
                manhattan(position, self._goal_cell(goal)),
                0 if goal == STAGING_GOAL else 1,
            ),
        )
        chosen = ranked[0]
        if len(ranked) > 1 and obs[11] == 0:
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
