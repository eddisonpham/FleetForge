"""The random_valid controller: uniform over legal actions, keyed draws only."""

from __future__ import annotations

from fleetforge.controllers.base import Controller, StaticMap
from fleetforge.rng import STREAM_CTRL, draw_mod


class RandomValid(Controller):
    """Chooses uniformly among mask-true actions, in ascending code order."""

    id = "random_valid"
    source = "random"

    def __init__(self, agent_id: str, static_map: StaticMap, seed: int) -> None:
        super().__init__(agent_id, static_map, seed)

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        valid = [code for code, allowed in enumerate(mask) if allowed]
        if not valid:
            return 0
        pick = draw_mod(self.seed, STREAM_CTRL, len(valid), self.agent_index, tick)
        return valid[pick]


__all__ = ["RandomValid"]
