"""Initial world construction from a resolved scenario (docs/04 section 2)."""

from __future__ import annotations

from fleetforge.catalogue.entities import AMR_START, BELT_NOMINAL_SPEED, BELT_SLOTS
from fleetforge.scenario.models import Scenario
from fleetforge.world.state import Amr, Belt, Claw, Counters, Overlays, World


def build_initial_world(scenario: Scenario) -> World:
    """The tick-0 world: AMRs at their start cells, empty containers, neutral overlays."""
    return World(
        tick=0,
        counters=Counters(),
        infeed=[],
        belt_a=Belt(slots=[-1] * BELT_SLOTS, progress=0, speed=BELT_NOMINAL_SPEED),
        belt_b=Belt(slots=[-1] * BELT_SLOTS, progress=0, speed=BELT_NOMINAL_SPEED),
        claw=Claw(phase=0, timer=0, held_box=-1),
        staging=[],
        amrs=[Amr(x=x, y=y, carrying=-1) for x, y in AMR_START],
        boxes=[],
        overlays=Overlays(),
        active_events=[],
    )


def empty_world() -> World:
    """A neutral world with AMRs at their documented start cells (test helper)."""
    return World(
        tick=0,
        counters=Counters(),
        infeed=[],
        belt_a=Belt(slots=[-1] * BELT_SLOTS, progress=0, speed=BELT_NOMINAL_SPEED),
        belt_b=Belt(slots=[-1] * BELT_SLOTS, progress=0, speed=BELT_NOMINAL_SPEED),
        claw=Claw(phase=0, timer=0, held_box=-1),
        staging=[],
        amrs=[Amr(x=x, y=y, carrying=-1) for x, y in AMR_START],
        boxes=[],
        overlays=Overlays(),
        active_events=[],
    )


__all__ = ["build_initial_world", "empty_world"]
