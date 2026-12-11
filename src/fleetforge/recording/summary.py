"""Integer summary computation from recorded rows (docs/07 section 5.6)."""

from __future__ import annotations

from typing import Any

from fleetforge.catalogue.entities import COUNTER_NAMES
from fleetforge.world.privileged import (
    BELT_BLOCK,
    BELT_COUNT_INDEX,
    BELTS_START,
    claw_offset,
)


def nearest_rank(values: list[int], permille: int) -> int:
    """Nearest-rank percentile using integer arithmetic; 0 for an empty sample."""
    if not values:
        return 0
    ordered = sorted(values)
    rank = (permille * len(ordered) + 999) // 1000
    index = max(rank, 1) - 1
    return ordered[min(index, len(ordered) - 1)]


def queue_of_state(state: list[int]) -> int:
    """Queue size from a privileged vector: infeed, every belt and staging."""
    on_belts = 0
    for line in range(int(state[BELT_COUNT_INDEX])):
        start = BELTS_START + BELT_BLOCK * line + 2
        on_belts += sum(1 for value in state[start : start + 5] if value >= 0)
    staging = claw_offset(state) + 3
    return state[12] + on_belts + state[staging]


def build_summary(
    state_rows: list[dict[str, Any]],
    agent_rows: list[dict[str, Any]],
    event_rows: list[dict[str, Any]],
    box_rows: list[dict[str, Any]],
    chain_digest: str,
) -> dict[str, Any]:
    """Build the all-integer summary from the recorded tables."""
    ticks = len(state_rows) - 1
    if ticks < 1:
        ticks = max(len(state_rows), 1)
    final = state_rows[-1]["state"] if state_rows else [0] * 54
    counters = {name: int(final[index + 1]) for index, name in enumerate(COUNTER_NAMES)}
    delivered_times = [
        int(row["time_in_system"]) for row in box_rows if int(row["final_status"]) == 5
    ]
    queue_total = sum(queue_of_state(row["state"]) for row in state_rows)
    busy = sum(1 for row in state_rows if int(row["state"][claw_offset(row["state"])]) != 0)
    events_by_type: dict[str, int] = {}
    for row in event_rows:
        events_by_type[row["type"]] = events_by_type.get(row["type"], 0) + 1
    rewards_by_agent: dict[str, int] = {}
    components: dict[str, int] = {
        "delivered": 0,
        "rejected": 0,
        "dropped": 0,
        "queue": 0,
        "invalid_action": 0,
    }
    reward_names = ("delivered", "rejected", "dropped", "queue", "invalid_action")
    for row in agent_rows:
        agent = str(row["agent"])
        rewards_by_agent[agent] = rewards_by_agent.get(agent, 0) + int(row["reward"])
        for name, value in zip(reward_names, row["reward_components"], strict=True):
            components[name] += int(value)
    return {
        "counters": counters,
        "ticks": ticks,
        "throughput_per_1000_ticks": counters["delivered"] * 1000 // ticks if ticks else 0,
        "time_in_system_mean": sum(delivered_times) // len(delivered_times)
        if delivered_times
        else 0,
        "time_in_system_median": nearest_rank(delivered_times, 500),
        "time_in_system_p95": nearest_rank(delivered_times, 950),
        "max_infeed_count": max((int(row["state"][12]) for row in state_rows), default=0),
        "queue_mean_x1000": queue_total * 1000 // ticks if ticks else 0,
        "claw_busy_permille": busy * 1000 // ticks if ticks else 0,
        "events_total": len(event_rows),
        "events_by_type": events_by_type,
        "degraded_ticks": sum(1 for row in state_rows if row["active_events"]),
        "reward_totals": {
            "by_agent": rewards_by_agent,
            "by_component": components,
        },
        "chain_digest": chain_digest,
    }


__all__ = ["build_summary", "nearest_rank", "queue_of_state"]
