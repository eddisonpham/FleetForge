"""The idle controller: always NOOP (docs/08 section 3)."""

from __future__ import annotations

from fleetforge.controllers.base import Controller


class Idle(Controller):
    """Never acts; useful to watch disruptions with no control."""

    id = "idle"
    source = "scripted"

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        return 0


__all__ = ["Idle"]
