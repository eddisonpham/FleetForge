"""Offload pads and the layouts that use them (docs/04 section 2.1)."""

from __future__ import annotations

from fleetforge.catalogue.entities import STATUS_DELIVERED, STATUS_STAGING
from fleetforge.dynamics.tick import apply_tick
from fleetforge.scenario.layouts import LAYOUTS, layout_for
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.world.build import world_for_layout


def test_every_plant_layout_validates() -> None:
    """Every registered layout passes the same rules the API applies."""
    from fleetforge.scenario.layout_validation import validate_layout

    for layout_id, layout in LAYOUTS.items():
        validate_layout(layout)
        assert layout_id == layout.id


def test_hub_and_express_have_two_offload_pads() -> None:
    """The new plants declare a second pad; the old plants keep one."""
    hub = layout_for("plant_hub")
    express = layout_for("plant_express")
    assert len(hub.shelf_drops()) == 2
    assert len(express.shelf_drops()) == 2
    assert len(hub.belts) == 3
    assert len(express.belts) == 4
    assert len(hub.shelf_drops()) == 1 + len(hub.extra_shelf_drops)
    assert layout_for("default_workflow").shelf_drops() == (
        layout_for("default_workflow").shelf_drop,
    )


def _scenario(layout_id: str):
    raw = load_scenario("nominal").model_dump(mode="json")
    raw.update({"layout": layout_id, "horizon": 600})
    return build_scenario(raw)


def test_a_product_can_be_dropped_on_either_pad() -> None:
    """DROP at the second pad delivers the product, exactly like the first pad."""
    scenario = _scenario("plant_hub")
    layout = layout_for("plant_hub")
    world = world_for_layout(layout)
    second = layout.shelf_drops()[1]
    world.amrs[0].x, world.amrs[0].y = second
    box = world.add_box(STATUS_STAGING, 0, processed=1, material=3)
    world.amrs[0].carrying = box.id
    world.tick = 0
    apply_tick(world, scenario, 1, {"amr_0": 6, "amr_1": 0, "claw_0": 0})
    assert box.status == STATUS_DELIVERED
    assert box.delivered_tick == 0
    assert world.counters.delivered == 1
    assert world.amrs[0].carrying == -1
