"""The human controller: one externally supplied action per tick (docs/08 section 3)."""

from __future__ import annotations

from fleetforge.controllers.base import Controller, StaticMap


class Human(Controller):
    """Consumes the pending action supplied by the viewer or an API call."""

    id = "human"
    source = "human"

    def __init__(self, agent_id: str, static_map: StaticMap, seed: int) -> None:
        super().__init__(agent_id, static_map, seed)
        self.pending: int | None = None

    def reset(self) -> None:
        self.pending = None

    def submit(self, action: int) -> None:
        """Queue one action for the next tick."""
        self.pending = int(action)

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        if self.pending is None:
            return 0
        action = self.pending
        self.pending = None
        return action


__all__ = ["Human"]
