"""Joint AMR resolution (layout ``amr_resolution: "simultaneous"``), adapted from MAPF/PIBT."""

from __future__ import annotations

from dataclasses import replace

from fleetforge.catalogue.entities import (
    AMR_DOWN,
    AMR_LEFT,
    AMR_NOOP,
    AMR_RIGHT,
    AMR_UP,
    STATUS_CARRIED,
)
from fleetforge.dynamics.amr import resolve_amrs
from fleetforge.dynamics.masks import amr_mask
from fleetforge.scenario.layout_payload import layout_from_dict, layout_to_dict
from fleetforge.scenario.layouts import DEFAULT_LAYOUT
from fleetforge.world.build import world_for_layout

SIMULTANEOUS = replace(DEFAULT_LAYOUT, amr_resolution="simultaneous")


def _world(starts: tuple[tuple[int, int], ...] = ((5, 6), (5, 8))) -> object:
    layout = replace(SIMULTANEOUS, amr_starts=starts)
    world = world_for_layout(layout)
    return world


def test_mask_allows_occupied_target_only_in_simultaneous_mode() -> None:
    world = _world(((5, 6), (5, 7)))
    assert amr_mask(world, 0)[AMR_DOWN] is True
    sequential = world_for_layout(replace(DEFAULT_LAYOUT, amr_starts=((5, 6), (5, 7))))
    assert amr_mask(sequential, 0)[AMR_DOWN] is False


def test_swap_is_legal_in_one_tick() -> None:
    world = _world(((5, 6), (5, 7)))
    resolve_amrs(world, [AMR_DOWN, AMR_UP])
    assert (world.amrs[0].x, world.amrs[0].y) == (5, 7)
    assert (world.amrs[1].x, world.amrs[1].y) == (5, 6)
    assert world.counters.blocked_moves == 0


def test_follow_into_vacated_cell() -> None:
    world = _world(((5, 7), (5, 8)))
    resolve_amrs(world, [AMR_UP, AMR_UP])
    assert (world.amrs[0].x, world.amrs[0].y) == (5, 6)
    assert (world.amrs[1].x, world.amrs[1].y) == (5, 7)
    assert world.counters.blocked_moves == 0


def test_contested_cell_rotates_between_equal_robots() -> None:
    world = _world(((5, 6), (5, 8)))
    resolve_amrs(world, [AMR_DOWN, AMR_UP])
    assert (world.amrs[0].x, world.amrs[0].y) == (5, 7)
    assert (world.amrs[1].x, world.amrs[1].y) == (5, 8)
    assert world.counters.blocked_moves == 1

    world = _world(((5, 6), (5, 8)))
    world.tick = 1
    resolve_amrs(world, [AMR_DOWN, AMR_UP])
    assert (world.amrs[0].x, world.amrs[0].y) == (5, 6)
    assert (world.amrs[1].x, world.amrs[1].y) == (5, 7)
    assert world.counters.blocked_moves == 1


def test_carrier_wins_a_contested_cell() -> None:
    world = _world(((5, 6), (5, 8)))
    box = world.add_box(STATUS_CARRIED, world.tick)
    world.amrs[1].carrying = box.id
    resolve_amrs(world, [AMR_DOWN, AMR_UP])
    assert (world.amrs[0].x, world.amrs[0].y) == (5, 6)
    assert (world.amrs[1].x, world.amrs[1].y) == (5, 7)


def test_chain_into_a_stayer_is_refused() -> None:
    world = _world(((5, 6), (5, 7), (5, 8)))
    resolve_amrs(world, [AMR_DOWN, AMR_DOWN, AMR_NOOP])
    assert (world.amrs[0].x, world.amrs[0].y) == (5, 6)
    assert (world.amrs[1].x, world.amrs[1].y) == (5, 7)
    assert (world.amrs[2].x, world.amrs[2].y) == (5, 8)
    assert world.counters.blocked_moves == 2


def test_rotation_cycle_moves_all_four() -> None:
    world = _world(((5, 6), (5, 7), (6, 7), (6, 6)))
    resolve_amrs(world, [AMR_DOWN, AMR_RIGHT, AMR_UP, AMR_LEFT])
    assert (world.amrs[0].x, world.amrs[0].y) == (5, 7)
    assert (world.amrs[1].x, world.amrs[1].y) == (6, 7)
    assert (world.amrs[2].x, world.amrs[2].y) == (6, 6)
    assert (world.amrs[3].x, world.amrs[3].y) == (5, 6)
    assert world.counters.blocked_moves == 0


def test_simultaneous_resolution_is_deterministic() -> None:
    first = _world(((5, 6), (5, 8)))
    second = _world(((5, 6), (5, 8)))
    resolve_amrs(first, [AMR_DOWN, AMR_UP])
    resolve_amrs(second, [AMR_DOWN, AMR_UP])
    assert [(amr.x, amr.y) for amr in first.amrs] == [(amr.x, amr.y) for amr in second.amrs]
    assert first.counters.blocked_moves == second.counters.blocked_moves


def test_layout_payload_round_trip_keeps_resolution_mode() -> None:
    payload = layout_to_dict(SIMULTANEOUS)
    assert payload["amr_resolution"] == "simultaneous"
    parsed = layout_from_dict(payload)
    assert parsed.amr_resolution == "simultaneous"
    assert "amr_resolution" not in layout_to_dict(DEFAULT_LAYOUT)
