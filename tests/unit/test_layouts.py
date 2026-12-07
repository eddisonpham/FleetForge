"""T-LAY-1..5: layout spec, validation and path-based conveyor transport."""

from __future__ import annotations

from dataclasses import replace

import pytest

from fleetforge.catalogue.entities import (
    BELT_A_CELLS,
    BELT_B_CELLS,
    LAYOUT_ID,
)
from fleetforge.dynamics.belts import advance_belts
from fleetforge.errors import ScenarioError
from fleetforge.scenario.layouts import (
    DEFAULT_LAYOUT,
    BeltSpec,
    LayoutSpec,
    layout_for,
    validate_layout,
)
from fleetforge.server.protocol import layout_payload
from fleetforge.world.build import empty_world, world_for_layout


def l_shaped() -> LayoutSpec:
    """A small floor whose first conveyor turns a corner."""
    return LayoutSpec(
        id="l_shape",
        width=10,
        height=8,
        infeed_buffer=(0, 0),
        infeed_pick=(1, 0),
        belt_load=(2, 0),
        belts=(
            BeltSpec(id="belt_a", path=((3, 0), (4, 0), (5, 0), (5, 1), (5, 2))),
            BeltSpec(id="belt_b", path=((6, 2), (7, 2)), receives_from="belt_a"),
        ),
        claw_base=(8, 2),
        staging=(9, 2),
        staging_pick=(8, 3),
        shelf_drop=(9, 1),
        shelf=((9, 0), (8, 0)),
        obstacles=(),
        amr_starts=((1, 2), (7, 5)),
    )


def test_default_layout_matches_the_world_spec() -> None:
    layout = layout_for(LAYOUT_ID)
    assert layout is DEFAULT_LAYOUT
    assert layout.belt(0).path == BELT_A_CELLS
    assert layout.belt(1).path == BELT_B_CELLS
    assert layout.belt(1).receives_from == "belt_a"
    assert layout.claw_pick() == (13, 5)
    assert layout.standable(2, 5) and not layout.standable(4, 5)
    validate_layout(layout)


def test_unknown_layout_is_rejected() -> None:
    with pytest.raises(ScenarioError):
        layout_for("does_not_exist")


def test_validation_rejects_a_broken_path() -> None:
    broken = replace(
        l_shaped(),
        belts=(BeltSpec(id="belt_a", path=((3, 0), (4, 0), (6, 0))),),
    )
    with pytest.raises(ScenarioError) as error:
        validate_layout(broken)
    assert "contiguous" in str(error.value)


def test_validation_rejects_overlapping_elements() -> None:
    overlapping = replace(l_shaped(), obstacles=((4, 0),))
    with pytest.raises(ScenarioError) as error:
        validate_layout(overlapping)
    assert "overlap" in str(error.value)


def test_validation_rejects_an_amr_start_on_a_belt() -> None:
    bad = replace(l_shaped(), amr_starts=((1, 2), (4, 0)))
    with pytest.raises(ScenarioError) as error:
        validate_layout(bad)
    assert "not standable" in str(error.value)


def test_world_uses_layout_slots_and_starts() -> None:
    world = world_for_layout(l_shaped())
    assert len(world.belt_a.slots) == 5
    assert len(world.belt_b.slots) == 2
    assert [(amr.x, amr.y) for amr in world.amrs] == [(1, 2), (7, 5)]
    assert world.layout.id == "l_shape"


def test_boxes_travel_around_the_corner_and_hand_off() -> None:
    world = world_for_layout(l_shaped())
    world.belt_a.slots[0] = 42
    for _ in range(4):
        world.belt_a.progress = 1000
        advance_belts(world)
    assert world.belt_a.slots[4] == 42
    world.belt_a.progress = 1000
    advance_belts(world)
    assert world.belt_a.slots[4] == -1
    assert world.belt_b.slots[0] == 42


def test_default_world_is_unchanged() -> None:
    world = empty_world()
    assert len(world.belt_a.slots) == 5 and len(world.belt_b.slots) == 5
    assert world.layout is DEFAULT_LAYOUT
    assert [(amr.x, amr.y) for amr in world.amrs] == [(2, 7), (16, 7)]


def test_payload_exposes_paths_and_starts() -> None:
    payload = layout_payload(l_shaped())
    assert payload["id"] == "l_shape"
    assert payload["cells"]["belt_a"] == [[3, 0], [4, 0], [5, 0], [5, 1], [5, 2]]
    assert payload["belts"][1]["receives_from"] == "belt_a"
    assert payload["amr_starts"] == [[1, 2], [7, 5]]
