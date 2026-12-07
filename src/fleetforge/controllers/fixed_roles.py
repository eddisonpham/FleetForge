"""The fixed_roles controller: one supplier, one taker, claw as specified."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_DROP, AMR_PICK
from fleetforge.controllers.base import Controller


class FixedRoles(Controller):
    """amr_0 supplies the belt, amr_1 takes from staging, the claw ping-pongs."""

    id = "fixed_roles"
    source = "scripted"

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.agent_id == "claw_0":
            return self._claw_action(mask)
        position = (obs[1], obs[2])
        carrying = obs[3] != 0
        if self.agent_id == "amr_0":  # the lead AMR supplies the belt
            pickup_goal, drop_goal = "infeed_pick", "belt_load"
        else:
            pickup_goal, drop_goal = "staging_pick", "shelf_drop"
        if not carrying:
            if mask[AMR_PICK]:
                return AMR_PICK
            return self.static_map.step_toward(pickup_goal, position, mask)
        if mask[AMR_DROP]:
            return AMR_DROP
        return self.static_map.step_toward(drop_goal, position, mask)


__all__ = ["FixedRoles"]
