"""Reward components and per-agent scalars (docs/05 section 5), milli-reward units."""

from __future__ import annotations

from fleetforge.world.state import World

DELIVERED_REWARD = 1000
REJECTED_REWARD = -500
DROPPED_REWARD = -1000
QUEUE_REWARD = -2
INVALID_ACTION_REWARD = -10

COMPONENT_NAMES = ("delivered", "rejected", "dropped", "queue", "invalid_action")


def queue_size(world: World) -> int:
    """Boxes in the infeed, on both belts and in staging at the end of the tick."""
    belt_a, belt_b = world.belt_counts()
    return len(world.infeed) + belt_a + belt_b + len(world.staging)


def reward_components(
    world: World, before: dict[str, int], penalized: list[bool]
) -> list[list[int]]:
    """Components per agent, in the documented order; the team part is shared."""
    delivered = world.counters.delivered - before["delivered"]
    rejected = world.counters.rejected - before["rejected"]
    dropped = world.counters.dropped - before["dropped"]
    team = [
        delivered * DELIVERED_REWARD,
        rejected * REJECTED_REWARD,
        dropped * DROPPED_REWARD,
        queue_size(world) * QUEUE_REWARD,
    ]
    return [
        [*team, INVALID_ACTION_REWARD if penalized[index] else 0] for index in range(len(penalized))
    ]


def scalars(components: list[list[int]]) -> list[int]:
    """Per-agent scalar reward: the sum of its components."""
    return [sum(row) for row in components]


__all__ = [
    "COMPONENT_NAMES",
    "DELIVERED_REWARD",
    "DROPPED_REWARD",
    "INVALID_ACTION_REWARD",
    "QUEUE_REWARD",
    "REJECTED_REWARD",
    "queue_size",
    "reward_components",
    "scalars",
]
