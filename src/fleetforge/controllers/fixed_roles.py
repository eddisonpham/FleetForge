"""The scripted post controllers: one post per AMR, one taker per staging pickup (docs/08)."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.allocation import SUPPLY, post_for
from fleetforge.controllers.base import Controller


class PostWorker(Controller):
    """AMR k works post k, everyone else holds its start cell, the claw ping-pongs."""

    id = "fixed_roles"
    source = "scripted"

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id.startswith("claw_"):
            return self._claw_action(mask)
        position = (obs[1], obs[2])
        carrying = obs[3]
        post = post_for(self.static_map, self.agent_index)
        if post is None:
            if carrying == 2:
                return self.advance(self.pad_goal(position), position, mask, carrying)
            if carrying == 1:
                return self.advance(self.nearest_supply(position), position, mask, carrying)
            # Every post has an owner: the spare crew waits on its own bay, never on a station
            # cell where it would block a taker.
            home = f"start_{self.agent_index}"
            if home in self.static_map.goals:
                return self.advance(home, position, mask, carrying)
            self.stalled = 0
            return 0
        if not carrying:
            # Take only from this post's own station. Grabbing stock at another taker's pickup
            # sends two loaded robots through the same narrow staging pocket, head-on.
            if mask[AMR_PICK] and position == self.static_map.goal_cell(post.pickup):
                self.stalled = 0
                return AMR_PICK
            return self.advance(post.pickup, position, mask, carrying)
        if mask[AMR_DROP]:
            self.stalled = 0
            return AMR_DROP
        if carrying == 2 or post.kind == SUPPLY:
            return self.advance(post.drop, position, mask, carrying)
        return self.advance(self.nearest_supply(position), position, mask, carrying)


class FixedRoles(PostWorker):
    """Post discipline with lane-order posts; the default scripted controller."""


__all__ = ["FixedRoles", "PostWorker"]
