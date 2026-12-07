"""The six example plants (D-024): valid, distinct, turning and variable-fleet."""

from __future__ import annotations

from fleetforge.scenario.layouts import LAYOUTS, layout_for, validate_layout
from fleetforge.scenario.plants import PLANT_LAYOUTS


def has_turn(path: tuple[tuple[int, int], ...]) -> bool:
    deltas = {(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:], strict=False)}
    return len({"h" if dx else "v" for dx, _ in deltas}) > 1


def test_plants_are_registered_and_valid() -> None:
    assert set(PLANT_LAYOUTS) == {
        "plant_l_shape",
        "plant_zigzag",
        "plant_dual_line",
        "plant_loop",
        "plant_compact",
        "plant_wide",
    }
    for name, layout in PLANT_LAYOUTS.items():
        validate_layout(layout)
        assert layout_for(name) is LAYOUTS[name]
        assert has_turn(layout.belts[0].path) or has_turn(layout.belts[1].path), name


def test_plants_are_distinct_and_use_more_than_the_default_fleet() -> None:
    signatures = {
        tuple(belt.path for belt in layout.belts) + (layout.amr_starts,)
        for layout in PLANT_LAYOUTS.values()
    }
    assert len(signatures) == len(PLANT_LAYOUTS)
    fleets = {len(layout.amr_starts) for layout in PLANT_LAYOUTS.values()}
    assert fleets == {2, 3, 4}
