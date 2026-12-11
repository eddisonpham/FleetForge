"""The fixed_roles controller: one supplier, one taker, claw as specified (docs/08)."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.base import WORK_CELLS, Controller


class FixedRoles(Controller):
    """amr_0 supplies the belt, amr_1 takes from staging, the claw ping-pongs.

    A plant has one infeed cell, one belt entry, one staging pickup and one shelf drop, so two
    AMRs cover the whole chain. Any further AMR holds its start cell instead of queueing on the
    taker's pickup cell, which used to wedge four- and six-AMR fleets on a single corridor.
    """

    id = "fixed_roles"
    source = "scripted"

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id == "claw_0":
            return self._claw_action(mask)
        position = (obs[1], obs[2])
        carrying = obs[3]
        if self.agent_index == 0:
            pickup_goal, drop_goal = "infeed_pick", "belt_load"
        elif self.agent_index < WORK_CELLS or carrying:
            pickup_goal, drop_goal = "staging_pick", "shelf_drop"
        else:
            self.stalled = 0
            return 0  # the chain has no work for a third AMR; keep the stations clear
        if not carrying:
            if mask[AMR_PICK]:
                self.stalled = 0
                return AMR_PICK
            return self.advance(pickup_goal, position, mask, carrying)
        if mask[AMR_DROP]:
            self.stalled = 0
            return AMR_DROP
        return self.advance(drop_goal, position, mask, carrying)


__all__ = ["FixedRoles", "WORK_CELLS"]
