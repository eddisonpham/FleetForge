"""Integer summary computation from recorded rows (docs/07 section 5.6)."""

from __future__ import annotations

from typing import Any

from fleetforge.catalogue.economics import build_economics
from fleetforge.catalogue.entities import COUNTER_NAMES
from fleetforge.catalogue.materials import MATERIAL_NAMES, PRODUCTS, material_price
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


def counter_at(state: list[int], name: str) -> int:
    """One counter from a privileged vector row."""
    return int(state[1 + COUNTER_NAMES.index(name)])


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
    final = state_rows[-1]["state"] if state_rows else [0] * 56
    counters = {name: int(final[index + 1]) for index, name in enumerate(COUNTER_NAMES)}
    completed = [
        int(row["time_in_system"])
        for row in box_rows
        if int(row["final_status"]) in (5, 8) and int(row["time_in_system"]) >= 0
    ]
    revenue = sum(
        material_price(int(row["material"])) for row in box_rows if row["final_status"] == 8
    )
    holding_ticks = sum(
        counter_at(row["state"], "delivered") - counter_at(row["state"], "shipped")
        for row in state_rows
    )
    queue_total = sum(queue_of_state(row["state"]) for row in state_rows)
    busy = sum(1 for row in state_rows if int(row["state"][claw_offset(row["state"])]) != 0)
    events_by_type: dict[str, int] = {}
    for row in event_rows:
        events_by_type[row["type"]] = events_by_type.get(row["type"], 0) + 1
    products = {MATERIAL_NAMES[material]: 0 for material in PRODUCTS}
    shipped_products = {MATERIAL_NAMES[material]: 0 for material in PRODUCTS}
    for row in box_rows:
        material = int(row["material"])
        if material not in PRODUCTS:
            continue
        products[MATERIAL_NAMES[material]] += 1
        if int(row["final_status"]) == 8:
            shipped_products[MATERIAL_NAMES[material]] += 1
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
        "throughput_per_1000_ticks": counters["shipped"] * 1000 // ticks if ticks else 0,
        "delivered_per_1000_ticks": counters["delivered"] * 1000 // ticks if ticks else 0,
        "time_in_system_mean": sum(completed) // len(completed) if completed else 0,
        "time_in_system_median": nearest_rank(completed, 500),
        "time_in_system_p95": nearest_rank(completed, 950),
        "max_infeed_count": max((int(row["state"][12]) for row in state_rows), default=0),
        "queue_mean_x1000": queue_total * 1000 // ticks if ticks else 0,
        "claw_busy_permille": busy * 1000 // ticks if ticks else 0,
        "products": products,
        "shipped_products": shipped_products,
        "events_total": len(event_rows),
        "events_by_type": events_by_type,
        "degraded_ticks": sum(1 for row in state_rows if row["active_events"]),
        "reward_totals": {
            "by_agent": rewards_by_agent,
            "by_component": components,
        },
        "economics": build_economics(counters, revenue, ticks, holding_ticks),
        "chain_digest": chain_digest,
    }


__all__ = ["build_summary", "counter_at", "nearest_rank", "queue_of_state"]
