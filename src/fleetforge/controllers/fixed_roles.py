"""The fixed_roles controller: one post per AMR, one taker per staging pickup (docs/08).

A post is one infeed pickup plus the belt load cell it feeds, or one staging pickup plus the
offload pad it drops on. Agent ``k`` works post ``k``; a robot above the post count holds its start
cell instead of queueing on the taker's pickup cell and wedging the corridor. The claw ping-pongs.
"""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.allocation import SUPPLY, post_for
from fleetforge.controllers.base import Controller


class FixedRoles(Controller):
    """AMR k works post k, everyone else holds its start cell, the claw ping-pongs."""

    id = "fixed_roles"
    source = "scripted"

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id == "claw_0":
            return self._claw_action(mask)
        position = (obs[1], obs[2])
        carrying = obs[3]
        post = post_for(self.static_map, self.agent_index)
        if post is None:
            if carrying == 2:
                return self.advance(self.pad_goal(position), position, mask, carrying)
            if carrying == 1:
                return self.advance(self.nearest_supply(position), position, mask, carrying)
            self.stalled = 0
            return 0  # every post has an owner; keep the hand-off corridors clear
        if not carrying:
            if mask[AMR_PICK]:
                self.stalled = 0
                return AMR_PICK
            return self.advance(post.pickup, position, mask, carrying)
        if mask[AMR_DROP]:
            self.stalled = 0
            return AMR_DROP
        if carrying == 2 or post.kind == SUPPLY:
            return self.advance(post.drop, position, mask, carrying)
        return self.advance(self.nearest_supply(position), position, mask, carrying)


__all__ = ["FixedRoles"]
