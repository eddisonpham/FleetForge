"""Action masks (docs/05 section 3). Nominal rules only; disruptions never appear."""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    AGENTS,
    CLAW_HOLDING,
    CLAW_IDLE,
    MOVE_DELTAS,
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
        mask.append(world.layout.standable(*target) and target not in others)
    cell = (amr.x, amr.y)
    layout = world.layout
    can_pick = amr.carrying < 0 and (
        (cell in layout.pick_cells() and len(world.infeed) > 0)
        or (cell in layout.staging_pick_cells() and len(world.staging) > 0)
    )
    can_drop = False
    if amr.carrying >= 0:
        box = world.box(amr.carrying)
        loads = layout.belt_loads
        can_load = (
            box.processed == 0 and cell in loads and world.belts[loads.index(cell)].slots[0] == -1
        )
        can_drop = can_load or (cell in layout.shelf_drops() and box.processed == 1)
    mask.append(can_pick)
    mask.append(can_drop)
    return mask


def claw_mask(world: World) -> list[bool]:
    """Mask for the claw station."""
    output = world.output_belt()
    return [
        True,
        world.claw.phase == CLAW_IDLE and output.slots[world.layout.claw_pick_slot()] >= 0,
        world.claw.phase == CLAW_HOLDING,
    ]


def masks(world: World) -> dict[str, list[bool]]:
    """Masks for every agent in agent order."""
    result = {f"amr_{index}": amr_mask(world, index) for index in range(len(world.amrs))}
    result["claw_0"] = claw_mask(world)
    return result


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
