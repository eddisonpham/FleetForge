"""The recovery_aware controller: post discipline that parks a robot with an active fault."""

from __future__ import annotations

from fleetforge.controllers.fixed_roles import PostWorker


class RecoveryAware(PostWorker):
    """Post work, but a faulted robot waits instead of fighting its sensor noise."""

    id = "recovery_aware"
    source = "heuristic"

    def act(self, obs: list[int], mask: list[bool], tick: int) -> int:
        faulted = self.agent_id != "claw_0" and obs[4] == 1
        return 0 if faulted else super().act(obs, mask, tick)


__all__ = ["RecoveryAware"]
