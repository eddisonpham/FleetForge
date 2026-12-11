"""The recovery_aware controller: pressure-scored pickups, aware of outages at O0."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.base import Controller, StaticMap
from fleetforge.controllers.pathfinding import manhattan

STAGING_GOAL = "staging_pick"
INFEED_WEIGHT = 4
STAGING_WEIGHT = 12


class RecoveryAware(Controller):
    """Pressure scoring plus peer-outage awareness from the oracle block."""

    id = "recovery_aware"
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
        if obs[4] == 1:
            return 0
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
        """Score every pickup by pressure and distance, so an idle crew still splits."""
        candidates = self._candidates()
        scores = {goal: self._score(goal, position) for goal in candidates}
        chosen = max(
            candidates,
            key=lambda goal: (scores[goal], 1 if goal == STAGING_GOAL else 0),
        )
        if len(candidates) > 1 and self._peer_available(obs) and obs[11] == 0:
            peer = (obs[9], obs[10])
            target = self._goal_cell(chosen)
            if manhattan(peer, target) < manhattan(position, target):
                chosen = next(goal for goal in candidates if goal != chosen)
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

    def _score(self, goal: str, position: tuple[int, int]) -> int:
        weight = STAGING_WEIGHT if goal == STAGING_GOAL else INFEED_WEIGHT
        distance = manhattan(position, self._goal_cell(goal))
        return weight * self.remembered.get(goal, 0) - distance

    def _peer_available(self, obs: list[int]) -> bool:
        peer_target = 4 if self.agent_id == "amr_0" else 3
        return obs[20 + peer_target] == 0

    def _goal_cell(self, goal: str) -> tuple[int, int]:
        """The goal cell of the layout being simulated, never a default-layout constant."""
        return self.static_map.goal_cell(goal)


__all__ = ["RecoveryAware"]
