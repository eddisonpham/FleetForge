"""Initial world construction from a resolved scenario (docs/04 section 2)."""

from __future__ import annotations

from fleetforge.catalogue.entities import BELT_NOMINAL_SPEED
from fleetforge.catalogue.materials import VAN_AWAY, VAN_FIRST_DOCK
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, LayoutSpec, layout_for
from fleetforge.scenario.models import Scenario
from fleetforge.world.state import (
    Amr,
    Belt,
    Claw,
    Counters,
    Overlays,
    Processor,
    Van,
    World,
)


def _belt(slots: int) -> Belt:
    return Belt(slots=[-1] * slots, progress=0, speed=BELT_NOMINAL_SPEED)


def world_for_layout(layout: LayoutSpec) -> World:
    """The tick-0 world for a layout: AMRs at their starts, empty containers and lines."""
    return World(
        tick=0,
        counters=Counters(),
        belts=[_belt(len(spec.path)) for spec in layout.belts],
        staging=[],
        assembler=[],
        van=Van(phase=VAN_AWAY, timer=VAN_FIRST_DOCK, load=0),
        amrs=[Amr(x=x, y=y, carrying=-1) for x, y in layout.amr_starts],
        boxes=[],
        overlays=Overlays(),
        active_events=[],
        layout=layout,
        infeed_buffers=[[] for _ in layout.infeed_buffers()],
        claws=[Claw() for _ in layout.claw_specs()],
        processors=[
            Processor(id=spec.id, belt=spec.belt_index, cell=spec.cell, ticks=spec.ticks)
            for spec in layout.processors
        ],
    )


def build_initial_world(scenario: Scenario) -> World:
    """The tick-0 world for a scenario's layout."""
    return world_for_layout(layout_for(scenario.layout))


def empty_world() -> World:
    """A neutral world on the default layout (test helper)."""
    return world_for_layout(DEFAULT_LAYOUT)


__all__ = ["build_initial_world", "empty_world", "world_for_layout"]
