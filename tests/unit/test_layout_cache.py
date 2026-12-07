"""Derived layout geometry is precomputed once and stays immutable (refactor step 29)."""

from __future__ import annotations

from dataclasses import replace

from fleetforge.scenario.layouts import DEFAULT_LAYOUT


def test_blocked_set_is_precomputed_and_shared() -> None:
    layout = DEFAULT_LAYOUT
    assert isinstance(layout.blocked(), frozenset)
    assert layout.blocked() is layout.blocked()
    assert layout.belts[0].path[0] in layout.blocked()
    assert layout.obstacles[0] in layout.blocked() if layout.obstacles else True


def test_replacing_a_layout_recomputes_blocked_cells() -> None:
    prop = ("pallet", (5, 9))
    layout = replace(DEFAULT_LAYOUT, props=(prop,))
    assert prop[1] in layout.blocked()
    assert not layout.standable(*prop[1])
    assert prop[1] not in DEFAULT_LAYOUT.blocked()
    assert layout == replace(DEFAULT_LAYOUT, props=(prop,))
