"""The greedy_nearest controller: every working AMR takes the nearest pickup job (docs/08)."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.base import Controller, StaticMap
from fleetforge.controllers.pathfinding import manhattan

STAGING_GOAL = "staging_pick"


class GreedyNearest(Controller):
    """Distance-ranked pickup choice with remembered remote counts."""

    id = "greedy_nearest"
    source = "heuristic"

    def __init__(self, agent_id: str, static_map: StaticMap, seed: int) -> None:
        super().__init__(agent_id, static_map, seed)
        self.remembered = self._fresh_memory()

    def _fresh_memory(self) -> dict[str, int]:
        return dict.fromkeys((*self.static_map.pickups, STAGING_GOAL), 0)

    def reset(self) -> None:
        super().reset()
        self.remembered = self._fresh_memory()

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id == "claw_0":
            return self._claw_action(mask)
        position = (obs[1], obs[2])
        carrying = obs[3]
        if not carrying and self.agent_index >= self.static_map.work_cells:
            self.stalled = 0
            return 0  # every lane has an owner; a spare AMR would wedge the corridors
        if carrying:
            goal = self._drop_goal(position) if carrying == 1 else "shelf_drop"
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
            for goal in self.static_map.pickups:
                self.remembered[goal] = obs[12]
        if obs[16] >= 0:
            self.remembered[STAGING_GOAL] = obs[16]

    def choose_goal(self, position: tuple[int, int], obs: list[int]) -> str:
        """Rank every pickup: stock first, then distance, staging on a tie.

        All pickup cells are always candidates. Excluding an empty lane sent every AMR at the
        same loaded cell, and with a one-cell hand-off approach the second AMR then blocked the
        first: the crew stalled at zero deliveries.
        """
        candidates = self._candidates()
        ranked = sorted(
            candidates,
            key=lambda goal: (
                0 if self.remembered.get(goal, 0) > 0 else 1,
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

    def _candidates(self) -> list[str]:
        """This AMR's own lane pickup, or staging for the spare AMR (lane discipline)."""
        lanes = self.static_map.lanes
        if self.agent_index >= len(lanes):
            return [STAGING_GOAL]
        return [lanes[self.agent_index][0]]

    def _drop_goal(self, position: tuple[int, int]) -> str:
        """The load cell of this AMR's lane, or the nearest one for a spare carrier."""
        lanes = self.static_map.lanes
        if self.agent_index < len(lanes):
            return lanes[self.agent_index][1]
        return self.nearest_supply(position)

    def _goal_cell(self, goal: str) -> tuple[int, int]:
        """The goal cell of the layout being simulated, never a default-layout constant."""
        return self.static_map.goal_cell(goal)


__all__ = ["GreedyNearest"]
