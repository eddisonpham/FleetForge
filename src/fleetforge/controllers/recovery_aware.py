"""The recovery_aware controller: pressure-scored pickups, aware of outages at O0."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.allocation import SUPPLY, Station, post_for
from fleetforge.controllers.base import Controller, StaticMap
from fleetforge.controllers.pathfinding import manhattan

INFEED_WEIGHT = 4
STAGING_WEIGHT = 12


class RecoveryAware(Controller):
    """Pressure scoring plus peer-outage awareness from the oracle block."""

    id = "recovery_aware"
    source = "heuristic"

    def __init__(self, agent_id: str, static_map: StaticMap, seed: int) -> None:
        super().__init__(agent_id, static_map, seed)
        self.remembered = self._fresh_memory()
        self.post = post_for(static_map, self.agent_index)

    def _fresh_memory(self) -> dict[str, int]:
        names = (*self.static_map.pickups, *self.static_map.staging)
        return dict.fromkeys(names, 0)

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
        if not carrying and self.post is None:
            self.stalled = 0
            return 0  # every post has an owner; a spare AMR would wedge the corridors
        if carrying:
            goal = self._drop_goal(position) if carrying == 1 else self._product_goal(position)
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
            for goal in self.static_map.staging:
                self.remembered[goal] = obs[16]

    def choose_goal(self, position: tuple[int, int], obs: list[int]) -> str:
        """Score every pickup by pressure and distance, so an idle crew still splits."""
        candidates = self._candidates()
        scores = {goal: self._score(goal, position) for goal in candidates}
        mine = self._post_pickup()
        chosen = max(
            candidates,
            key=lambda goal: (scores[goal], 0 if goal == mine else 1),
        )
        if len(candidates) > 1 and self._peer_available(obs) and obs[11] == 0:
            peer = (obs[9], obs[10])
            target = self._goal_cell(chosen)
            if manhattan(peer, target) < manhattan(position, target):
                chosen = next(goal for goal in candidates if goal != chosen)
        return chosen

    def _candidates(self) -> list[str]:
        """The pickup cell of this robot's own post; lane discipline keeps the crew apart."""
        return [self._post_pickup()]

    def _post_pickup(self) -> str:
        """The pickup goal of this robot's own post."""
        post = self.post
        if post is not None:
            return post.pickup
        return self.static_map.pickups[0] if self.static_map.pickups else "staging_pick_0"

    def _drop_goal(self, position: tuple[int, int]) -> str:
        """The load cell of this robot's own post, or the nearest one for a spare."""
        post = self.post
        if post is not None and post.kind == SUPPLY:
            return post.drop
        return self.nearest_supply(position)

    def _product_goal(self, position: tuple[int, int]) -> str:
        """The offload pad of this robot's own post, or the nearest pad for a spare."""
        post: Station | None = self.post
        if post is not None and post.kind != SUPPLY:
            return post.drop
        return self.pad_goal(position)

    def _score(self, goal: str, position: tuple[int, int]) -> int:
        weight = STAGING_WEIGHT if goal.startswith("staging") else INFEED_WEIGHT
        distance = manhattan(position, self._goal_cell(goal))
        return weight * self.remembered.get(goal, 0) - distance

    def _peer_available(self, obs: list[int]) -> bool:
        peer_target = 4 if self.agent_id == "amr_0" else 3
        return obs[20 + peer_target] == 0

    def _goal_cell(self, goal: str) -> tuple[int, int]:
        """The goal cell of the layout being simulated, never a default-layout constant."""
        return self.static_map.goal_cell(goal)


__all__ = ["RecoveryAware"]
