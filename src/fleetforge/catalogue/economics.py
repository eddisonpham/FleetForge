"""Net profit and cost accounting (docs/04 section 9.5, D-045).

The same integer formula runs for a live session and for a recorded episode, so the viewer and
``summary.json`` always agree.
"""

from __future__ import annotations

from typing import Any

from fleetforge.catalogue.materials import (
    BLOCKED_MOVE_PENALTY,
    DROP_PENALTY,
    FEEDSTOCK_COST,
    HOLDING_COST,
    INVALID_ACTION_PENALTY,
    OPERATING_COST,
    REJECT_PENALTY,
)


def build_economics(
    counters: dict[str, int], revenue: int, ticks: int, holding_ticks: int
) -> dict[str, Any]:
    """Revenue, cost breakdown and net profit for one episode (all integers)."""
    costs = {
        "feedstock": int(counters.get("admitted", 0)) * FEEDSTOCK_COST,
        "operating": int(ticks) * OPERATING_COST,
        "holding": int(holding_ticks) * HOLDING_COST,
        "drops": int(counters.get("dropped", 0)) * DROP_PENALTY,
        "rejections": int(counters.get("rejected", 0)) * REJECT_PENALTY,
        "blocked_moves": int(counters.get("blocked_moves", 0)) * BLOCKED_MOVE_PENALTY,
        "invalid_actions": int(counters.get("invalid_actions", 0)) * INVALID_ACTION_PENALTY,
    }
    cost_total = sum(costs.values())
    profit = int(revenue) - cost_total
    return {
        "revenue": int(revenue),
        "costs": costs,
        "cost_total": cost_total,
        "profit": profit,
        "profit_per_1000_ticks": profit * 1000 // ticks if ticks else 0,
    }


__all__ = ["build_economics"]
