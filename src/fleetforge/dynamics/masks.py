"""Action masks (docs/05 section 3). Nominal rules only; disruptions never appear."""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    AGENTS,
    BELT_LOAD,
    CLAW_HOLDING,
    CLAW_IDLE,
    INFEED_PICK,
    MOVE_DELTAS,
    SHELF_DROP,
    STAGING_PICK,
    standable,
)
from fleetforge.world.state import World

AMR_MASK_LENGTH = 7
CLAW_MASK_LENGTH = 3


def amr_mask(world: World, index: int) -> list[bool]:
    """Mask for one AMR, evaluated on the start-of-tick state."""
    amr = world.amrs[index]
    others = {
        (other.x, other.y) for other_index, other in enumerate(world.amrs) if other_index != index
    }
    mask = [True]
    for action in (1, 2, 3, 4):
        dx, dy = MOVE_DELTAS[action]
        target = (amr.x + dx, amr.y + dy)
        mask.append(standable(*target) and target not in others)
    cell = (amr.x, amr.y)
    can_pick = amr.carrying < 0 and (
        (cell == INFEED_PICK and len(world.infeed) > 0)
        or (cell == STAGING_PICK and len(world.staging) > 0)
    )
    can_drop = False
    if amr.carrying >= 0:
        box = world.box(amr.carrying)
        can_drop = (cell == BELT_LOAD and box.processed == 0 and world.belt_a.slots[0] == -1) or (
            cell == SHELF_DROP and box.processed == 1
        )
    mask.append(can_pick)
    mask.append(can_drop)
    return mask


def claw_mask(world: World) -> list[bool]:
    """Mask for the claw station."""
    return [
        True,
        world.claw.phase == CLAW_IDLE and world.belt_b.slots[4] >= 0,
        world.claw.phase == CLAW_HOLDING,
    ]


def masks(world: World) -> dict[str, list[bool]]:
    """Masks for every agent in agent order."""
    return {
        "amr_0": amr_mask(world, 0),
        "amr_1": amr_mask(world, 1),
        "claw_0": claw_mask(world),
    }


def action_length(agent: str) -> int:
    """Number of discrete actions for one agent."""
    return CLAW_MASK_LENGTH if agent == "claw_0" else AMR_MASK_LENGTH


__all__ = [
    "AGENTS",
    "AMR_MASK_LENGTH",
    "CLAW_MASK_LENGTH",
    "action_length",
    "amr_mask",
    "claw_mask",
    "masks",
]
