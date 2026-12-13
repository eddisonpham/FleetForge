"""The plant layouts (D-024): valid, distinct, turning and variable-fleet."""

from __future__ import annotations

from dataclasses import replace

import pytest

from fleetforge.errors import ScenarioError
from fleetforge.scenario.layouts import LAYOUTS, layout_for, layout_to_dict, validate_layout
from fleetforge.scenario.plants import PLANT_LAYOUTS


def has_turn(path: tuple[tuple[int, int], ...]) -> bool:
    deltas = {(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:], strict=False)}
    return len({"h" if dx else "v" for dx, _ in deltas}) > 1


def test_plants_are_registered_and_valid() -> None:
    assert set(PLANT_LAYOUTS) == {
        "plant_starter",
        "plant_l_shape",
        "plant_hub",
        "plant_refinery",
        "plant_express",
        "plant_mega",
    }
    for name, layout in PLANT_LAYOUTS.items():
        validate_layout(layout)
        assert layout_for(name) is LAYOUTS[name]
        assert any(has_turn(belt.path) for belt in layout.belts), name


def test_props_survive_serialization_and_are_physical() -> None:
    layout = PLANT_LAYOUTS["plant_starter"]
    payload = layout_to_dict(layout)
    assert payload["props"][0] == {"kind": "pallet", "cell": [14, 8]}
    for _, cell in layout.props:
        assert not layout.standable(*cell)


def test_props_must_be_known_and_free() -> None:
    layout = PLANT_LAYOUTS["plant_hub"]
    with pytest.raises(ScenarioError, match="unknown prop"):
        validate_layout(
            replace(layout, props=(("forklift", (14, 10)),)),
        )
    with pytest.raises(ScenarioError, match="overlaps"):
        validate_layout(
            replace(layout, props=(("pallet", layout.belts[0].path[0]),)),
        )


def test_plants_are_distinct_and_use_more_than_the_default_fleet() -> None:
    signatures = {
        tuple(belt.path for belt in layout.belts)
        + (
            layout.infeed_buffers(),
            layout.processors,
            layout.claw_specs(),
            layout.amr_starts,
            layout.props,
        )
        for layout in PLANT_LAYOUTS.values()
    }
    assert len(signatures) == len(PLANT_LAYOUTS)
    fleets = {len(layout.amr_starts) for layout in PLANT_LAYOUTS.values()}
    assert fleets == {2, 4, 6}
    assert all(layout.props for layout in PLANT_LAYOUTS.values())
