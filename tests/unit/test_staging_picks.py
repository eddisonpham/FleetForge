"""Second staging pickup cell: two robots can take products at once (docs/04 section 2)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from fleetforge.catalogue.entities import STATUS_CARRIED, STATUS_STAGING
from fleetforge.dynamics.masks import amr_mask
from fleetforge.dynamics.tick import apply_tick
from fleetforge.errors import ScenarioError
from fleetforge.scenario.layout_validation import validate_layout
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.plants import PLANT_LAYOUTS
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.world.build import world_for_layout


def _scenario(layout_id: str):
    raw = load_scenario("nominal").model_dump(mode="json")
    raw.update({"layout": layout_id, "horizon": 600})
    return build_scenario(raw)


def test_the_busy_plants_have_a_second_staging_pick() -> None:
    """Every plant with a two-taker crew offers two takeaway posts and two pads."""
    for name in ("plant_hub", "plant_refinery", "plant_express", "plant_mega"):
        layout = PLANT_LAYOUTS[name]
        assert len(layout.staging_pick_cells()) == 2, name
        assert len(layout.shelf_drops()) >= 2, name
    starter = PLANT_LAYOUTS["plant_starter"]
    assert len(starter.staging_pick_cells()) == 1


def test_extra_staging_picks_touch_the_staging_cell() -> None:
    for layout in PLANT_LAYOUTS.values():
        for cell in layout.staging_picks:
            distance = abs(cell[0] - layout.staging[0]) + abs(cell[1] - layout.staging[1])
            assert distance == 1


def test_a_staging_pick_must_touch_the_staging_cell() -> None:
    layout = PLANT_LAYOUTS["plant_hub"]
    with pytest.raises(ScenarioError, match="next to the staging cell"):
        validate_layout(replace(layout, staging_picks=((0, 11),)))


def test_a_staging_pick_cannot_overlap_another_element() -> None:
    layout = PLANT_LAYOUTS["plant_hub"]
    with pytest.raises(ScenarioError, match="overlaps"):
        validate_layout(replace(layout, staging_picks=(layout.belts[0].path[0],)))


def test_pick_is_allowed_on_every_staging_pick() -> None:
    """The mask and the PICK action accept any staging pickup cell."""
    layout = layout_for("plant_hub")
    scenario = _scenario("plant_hub")
    for index, cell in enumerate(layout.staging_pick_cells()):
        world = world_for_layout(layout)
        world.amrs[0].x, world.amrs[0].y = cell
        box = world.add_box(STATUS_STAGING, 0, processed=1, material=3)
        world.staging.append(box.id)
        world.counters.bump("arrivals")
        world.counters.bump("admitted")
        assert amr_mask(world, 0)[5] is True
        apply_tick(world, scenario, 1, {"amr_0": 5, "amr_1": 0, "claw_0": 0})
        assert world.amrs[0].carrying == box.id, f"pick failed on staging pickup {index}"
        assert box.status == STATUS_CARRIED


def test_second_staging_pick_is_serialized() -> None:
    """The API and the builder speak the same layout document."""
    from fleetforge.scenario.layout_payload import layout_from_dict, layout_to_dict

    layout = layout_for("plant_hub")
    payload = layout_to_dict(layout)
    assert payload["cells"]["staging_picks"] == [list(cell) for cell in layout.staging_pick_cells()]
    assert layout_from_dict(payload).staging_pick_cells() == layout.staging_pick_cells()
