"""The greedy_nearest controller: every working AMR takes the nearest pickup job (docs/08)."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.allocation import SUPPLY, Station, post_for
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
        """Rank the pickups: stock first, then distance, the robot's own post on a tie.

        All pickup cells stay candidates. Excluding an empty lane sent every AMR at the same
        loaded cell, and with a one-cell hand-off approach the second AMR then blocked the first.
        """
        candidates = self._candidates()
        if len(candidates) == 1:
            return candidates[0]
        mine = self._post_pickup()
        ranked = sorted(
            candidates,
            key=lambda goal: (
                0 if self.remembered.get(goal, 0) > 0 else 1,
                manhattan(position, self._goal_cell(goal)),
                0 if goal == mine else 1,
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
        """The pickup cell of this robot's own post; lane discipline keeps the crew apart."""
        return [self._post_pickup()]

    def _post_pickup(self) -> str:
        """The pickup goal of this robot's own post."""
        post = self.post
        if post is not None:
            return post.pickup
        return self.static_map.pickups[0] if self.static_map.pickups else STAGING_GOAL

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

    def _goal_cell(self, goal: str) -> tuple[int, int]:
        """The goal cell of the layout being simulated, never a default-layout constant."""
        return self.static_map.goal_cell(goal)


__all__ = ["GreedyNearest"]
