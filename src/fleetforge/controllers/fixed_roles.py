"""The fixed_roles controller: one supplier per supply lane, one taker, claw as specified."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.base import Controller


class FixedRoles(Controller):
    """AMR k supplies lane k, the next AMR takes from staging, the claw ping-pongs.

    A supply lane is one infeed pickup cell plus the conveyor load cell it feeds. A plant
    therefore has ``lanes + 1`` working AMRs and any further AMR holds its start cell, instead of
    queueing on the taker's pickup cell and wedging the corridor.
    """

    id = "fixed_roles"
    source = "scripted"

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id == "claw_0":
            return self._claw_action(mask)
        position = (obs[1], obs[2])
        carrying = obs[3]
        lanes = self.static_map.lanes
        if carrying == 2:
            pickup_goal, drop_goal = "staging_pick", "shelf_drop"
        elif carrying == 1:
            pickup_goal = "infeed_pick"
            drop_goal = (
                lanes[self.agent_index][1]
                if self.agent_index < len(lanes)
                else self.nearest_supply(position)
            )
        elif self.agent_index < len(lanes):
            pickup_goal, drop_goal = lanes[self.agent_index]
        elif self.agent_index == len(lanes):
            pickup_goal, drop_goal = "staging_pick", "shelf_drop"
        else:
            self.stalled = 0
            return 0  # every station has an owner; keep the hand-off corridors clear
        if not carrying:
            if mask[AMR_PICK]:
                self.stalled = 0
                return AMR_PICK
            return self.advance(pickup_goal, position, mask, carrying)
        if mask[AMR_DROP]:
            self.stalled = 0
            return AMR_DROP
        return self.advance(drop_goal, position, mask, carrying)


__all__ = ["FixedRoles"]
