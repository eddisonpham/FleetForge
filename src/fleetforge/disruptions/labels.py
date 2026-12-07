"""Counterfactual labels for events (docs/06 section 7)."""

from __future__ import annotations

from fleetforge.catalogue.entities import STAGE_ROOT_BY_TARGET
from fleetforge.world.events import Event

STAGE_COUNT = 4
LATENCY_WINDOW = 30
NO_VALUE = -1


def compute_labels(
    full_exits: list[list[int]],
    counter_exits: list[list[int]],
    event: Event,
    horizon: int,
) -> dict[str, object]:
    """Compute every label of docs/06 section 7 from cumulative stage-exit series."""
    window_end = min(event.end + LATENCY_WINDOW, horizon)
    deficits: list[int] = []
    latencies: list[int] = []
    for stage in range(STAGE_COUNT):
        maximum = 0
        latency = NO_VALUE
        for tick in range(event.onset, window_end):
            if tick >= len(full_exits[stage]) or tick >= len(counter_exits[stage]):
                break
            deficit = counter_exits[stage][tick] - full_exits[stage][tick]
            maximum = max(maximum, deficit)
            if deficit >= 1 and latency == NO_VALUE:
                latency = tick - event.onset
        deficits.append(maximum)
        latencies.append(latency)
    affected = [stage for stage in range(STAGE_COUNT) if deficits[stage] >= 1]
    roots = STAGE_ROOT_BY_TARGET.get(event.target, ())
    cascade = _cascade_depth(affected, roots)
    symptoms = [latency for latency in latencies if latency >= 0]
    return {
        "stage_deficit": deficits,
        "stage_latency": latencies,
        "affected_stages": affected,
        "cascade_depth": cascade,
        "time_to_first_symptom": min(symptoms) if symptoms else NO_VALUE,
    }


def _cascade_depth(affected: list[int], roots: tuple[int, ...]) -> int:
    if not affected or not roots:
        return NO_VALUE
    return max(min(abs(stage - root) for root in roots) for stage in affected)


def final_deltas(full_counters: dict[str, int], counter_counters: dict[str, int]) -> dict[str, int]:
    """Final counter differences C - F for the three labelled counters."""
    return {
        "delta_delivered": counter_counters["delivered"] - full_counters["delivered"],
        "delta_rejected": counter_counters["rejected"] - full_counters["rejected"],
        "delta_dropped": counter_counters["dropped"] - full_counters["dropped"],
    }


__all__ = ["STAGE_COUNT", "compute_labels", "final_deltas"]
