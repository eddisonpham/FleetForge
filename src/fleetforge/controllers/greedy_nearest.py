"""The greedy_nearest controller: post discipline, kept for scenario and episode ids."""

from __future__ import annotations

from fleetforge.controllers.fixed_roles import PostWorker


class GreedyNearest(PostWorker):
    """Same post work as fixed_roles under its own id (docs/08 section 3)."""

    id = "greedy_nearest"
    source = "heuristic"


__all__ = ["GreedyNearest"]
