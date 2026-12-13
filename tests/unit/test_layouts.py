"""T-LAY-1..6: layout spec, validation and path-based conveyor transport."""

from __future__ import annotations

from dataclasses import replace

import pytest

from fleetforge.catalogue.entities import (
    BELT_A_CELLS,
    BELT_B_CELLS,
    LAYOUT_ID,
)
from fleetforge.disruptions.effects import compute_overlays
from fleetforge.dynamics.belts import advance_belts
from fleetforge.errors import ScenarioError
from fleetforge.scenario.layouts import (
    DEFAULT_LAYOUT,
    BeltSpec,
    LayoutSpec,
    layout_for,
    layout_from_dict,
    validate_layout,
)
from fleetforge.server.protocol import layout_payload
from fleetforge.world.build import empty_world, world_for_layout
from fleetforge.world.events import Event


def l_shaped() -> LayoutSpec:
    """A small floor whose first conveyor turns a corner."""
    return LayoutSpec(
        id="l_shape",
        width=10,
        height=8,
        infeed_buffer=(0, 0),
        infeed_pick=(1, 0),
        belt_loads=((2, 0),),
        belts=(
            BeltSpec(id="belt_0", path=((3, 0), (4, 0), (5, 0), (5, 1), (5, 2))),
            BeltSpec(id="belt_1", path=((6, 2), (7, 2)), receives_from="belt_0"),
        ),
        claw_base=(8, 2),
        staging=(9, 2),
        staging_pick=(8, 3),
        shelf_drop=(9, 1),
        shelf=((9, 0), (8, 0)),
        obstacles=(),
        amr_starts=((1, 2), (7, 5)),
    )


def many_lines() -> LayoutSpec:
    """A four-line chain with a load cell on each of the first three lines."""
    return LayoutSpec(
        id="many_lines",
        width=10,
        height=8,
        infeed_buffer=(0, 1),
        infeed_pick=(1, 1),
        extra_infeeds=((0, 0), (0, 2)),
        infeed_picks=((1, 0), (1, 2)),
        belt_loads=((2, 0), (7, 0), (5, 3)),
        belts=(
            BeltSpec(id="belt_0", path=((3, 0), (4, 0), (5, 0))),
            BeltSpec(id="belt_1", path=((6, 0), (6, 1), (6, 2)), receives_from="belt_0"),
            BeltSpec(id="belt_2", path=((6, 3), (6, 4), (6, 5)), receives_from="belt_1"),
            BeltSpec(id="belt_3", path=((7, 5), (8, 5)), receives_from="belt_2"),
        ),
        claw_base=(9, 5),
        staging=(9, 6),
        staging_pick=(8, 6),
        shelf_drop=(7, 6),
        shelf=((9, 7), (8, 7)),
        obstacles=(),
        amr_starts=((1, 2), (3, 2), (2, 5), (4, 5)),
    )


def test_default_layout_matches_the_world_spec() -> None:
    layout = layout_for(LAYOUT_ID)
    assert layout is DEFAULT_LAYOUT
    assert layout.belt(0).path == BELT_A_CELLS
    assert layout.belt(1).path == BELT_B_CELLS
    assert layout.belt(1).receives_from == "belt_0"
    assert layout.claw_pick() == (13, 5)
    assert layout.belt_loads == ((3, 5),)
    assert layout.standable(2, 5) and not layout.standable(4, 5)
    validate_layout(layout)


def test_unknown_layout_is_rejected() -> None:
    with pytest.raises(ScenarioError):
        layout_for("does_not_exist")


def test_validation_rejects_a_broken_path() -> None:
    broken = replace(
        l_shaped(),
        belts=(BeltSpec(id="belt_0", path=((3, 0), (4, 0), (6, 0))),),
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


def test_layout_accepts_many_conveyor_lines() -> None:
    """T-LAY-5: any number of chained lines validates and builds one belt each."""
    layout = many_lines()
    validate_layout(layout)
    world = world_for_layout(layout)
    assert len(world.belts) == 4
    assert [len(belt.slots) for belt in world.belts] == [3, 3, 3, 2]
    assert layout.claw_pick() == (8, 5)


def test_faults_address_the_line_they_name() -> None:
    """T-LAY-5: a conveyor target is the line with that index (decision D-037)."""
    world = world_for_layout(many_lines())
    events = [Event(0, 0, 0, 0, 10, 250), Event(1, 1, 3, 0, 10, 0)]
    _overlays, speeds = compute_overlays(events, len(world.belts))
    assert speeds == [250, 1000, 1000, 0]


def test_world_uses_layout_slots_and_starts() -> None:
    world = world_for_layout(l_shaped())
    assert len(world.belts[0].slots) == 5
    assert len(world.belts[1].slots) == 2
    assert [(amr.x, amr.y) for amr in world.amrs] == [(1, 2), (7, 5)]
    assert world.layout.id == "l_shape"


def test_boxes_travel_around_the_corner_and_hand_off() -> None:
    world = world_for_layout(l_shaped())
    world.belts[0].slots[0] = 42
    for _ in range(4):
        world.belts[0].progress = 1000
        advance_belts(world)
    assert world.belts[0].slots[4] == 42
    world.belts[0].progress = 1000
    advance_belts(world)
    assert world.belts[0].slots[4] == -1
    assert world.belts[1].slots[0] == 42


def test_default_world_is_unchanged() -> None:
    world = empty_world()
    assert [len(belt.slots) for belt in world.belts] == [5, 5]
    assert world.layout is DEFAULT_LAYOUT
    assert [(amr.x, amr.y) for amr in world.amrs] == [(2, 7), (16, 7)]


def test_builder_document_with_three_lines() -> None:
    """The floor builder may send three chained lines in one document."""
    document = {
        "id": "custom",
        "grid": {"width": 20, "height": 12},
        "cells": {
            "infeed_buffer": [1, 5],
            "infeed_pick": [2, 5],
            "belt_load": [3, 5],
            "belt_a": [[4, 5], [5, 5], [6, 5], [6, 6], [6, 7]],
            "belt_b": [[9, 8], [9, 9]],
            "claw_base": [10, 9],
            "staging": [11, 9],
            "staging_pick": [10, 10],
            "shelf_drop": [11, 10],
            "shelf": [[18, 3], [18, 4]],
            "obstacles": [],
        },
        "belts": [
            {
                "id": "belt_0",
                "path": [[4, 5], [5, 5], [6, 5], [6, 6], [6, 7]],
                "receives_from": None,
            },
            {"id": "belt_1", "path": [[6, 8], [7, 8], [8, 8]], "receives_from": "belt_0"},
            {"id": "belt_2", "path": [[9, 8], [9, 9]], "receives_from": "belt_1"},
        ],
        "amr_starts": [[2, 8], [12, 9]],
        "props": [],
    }
    layout = layout_from_dict(document)
    assert [belt.id for belt in layout.belts] == ["belt_0", "belt_1", "belt_2"]
    world = world_for_layout(layout)
    assert [len(belt.slots) for belt in world.belts] == [5, 3, 2]
    assert layout.claw_pick() == (9, 9)


def test_builder_document_with_two_supply_lanes() -> None:
    """A hand-built floor may feed two lines from two pickups (decision D-038)."""
    document = {
        "id": "custom",
        "grid": {"width": 20, "height": 12},
        "cells": {
            "infeed_buffer": [1, 5],
            "infeed_pick": [2, 5],
            "infeed_buffers": [[1, 5], [0, 4]],
            "infeed_picks": [[2, 5], [1, 4]],
            "belt_load": [3, 5],
            "belt_loads": [[3, 5], [6, 9]],
            "belt_a": [[4, 5], [5, 5], [6, 5], [6, 6], [6, 7]],
            "belt_b": [[9, 8], [9, 9]],
            "claw_base": [10, 9],
            "staging": [11, 9],
            "staging_pick": [10, 10],
            "shelf_drop": [11, 10],
            "shelf": [[18, 3], [18, 4]],
            "obstacles": [],
        },
        "belts": [
            {
                "id": "belt_0",
                "path": [[4, 5], [5, 5], [6, 5], [6, 6], [6, 7]],
                "receives_from": None,
            },
            {"id": "belt_1", "path": [[6, 8], [7, 8], [8, 8]], "receives_from": "belt_0"},
            {"id": "belt_2", "path": [[9, 8], [9, 9]], "receives_from": "belt_1"},
        ],
        "amr_starts": [[2, 8], [12, 9]],
        "props": [],
    }
    layout = layout_from_dict(document)
    assert layout.pick_cells() == ((2, 5), (1, 4))
    assert layout.belt_loads == ((3, 5), (6, 9))
    assert layout.load_index((6, 9)) == 1
    world = world_for_layout(layout)
    assert len(world.belts) == 3


def test_two_spawn_points_need_two_pickups() -> None:
    """A second spawn point without its own pickup is rejected."""
    document = {
        "id": "custom",
        "grid": {"width": 20, "height": 12},
        "cells": {
            "infeed_buffer": [1, 5],
            "infeed_pick": [2, 5],
            "infeed_buffers": [[1, 5], [0, 4]],
            "belt_loads": [[3, 5], [6, 9]],
            "belt_a": [[4, 5], [5, 5], [6, 5], [6, 6], [6, 7]],
            "belt_b": [[9, 8], [9, 9]],
            "claw_base": [10, 9],
            "staging": [11, 9],
            "staging_pick": [10, 10],
            "shelf_drop": [11, 10],
            "shelf": [[18, 3]],
            "obstacles": [],
        },
        "belts": [
            {
                "id": "belt_0",
                "path": [[4, 5], [5, 5], [6, 5], [6, 6], [6, 7]],
                "receives_from": None,
            },
            {"id": "belt_1", "path": [[6, 8], [7, 8], [8, 8]], "receives_from": "belt_0"},
            {"id": "belt_2", "path": [[9, 8], [9, 9]], "receives_from": "belt_1"},
        ],
        "amr_starts": [[2, 8], [12, 9]],
        "props": [],
    }
    with pytest.raises(ScenarioError):
        layout_from_dict(document)


def test_payload_exposes_paths_and_starts() -> None:
    payload = layout_payload(l_shaped())
    assert payload["id"] == "l_shape"
    assert payload["cells"]["belt_a"] == [[3, 0], [4, 0], [5, 0], [5, 1], [5, 2]]
    assert payload["cells"]["belt_loads"] == [[2, 0]]
    assert payload["belts"][1]["receives_from"] == "belt_0"
    assert payload["amr_starts"] == [[1, 2], [7, 5]]
