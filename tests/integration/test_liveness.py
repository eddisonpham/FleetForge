"""Liveness of the built-in plants (docs/12 T-CTL-7).

Conservation checks pass on a frozen floor: boxes are still on belts, in staging or in a claw,
so a plant that delivers nothing looks healthy. These tests assert flow and progress instead.
"""

from __future__ import annotations

import pytest

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.allocation import post_for, stations
from fleetforge.controllers.base import goal_cells, static_map_for
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, layout_for
from fleetforge.scenario.plants import PLANT_LAYOUTS
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.sim.simulator import Simulator

PLANTS = [DEFAULT_LAYOUT.id, *PLANT_LAYOUTS]
# Every navigating controller must keep every shipped plant flowing, not just `dispatch`
# (docs/12 T-CTL-7): fixed_roles, greedy_nearest and recovery_aware all delivered nothing
# before the shared stall breaker and the capacity-aware crew rule.
CONTROLLERS = ("dispatch", "fixed_roles", "greedy_nearest", "recovery_aware")
TICKS = 300
STUCK = 120
# A delivered product needs two raw boxes and the nominal demand is fixed, so the six-lane
# floors sell fewer products than the single-line starter in the same shift (D-044).
MIN_DELIVERIES = TICKS // 75


def scenario_for(plant: str):
    """The nominal scenario retargeted at one layout."""
    base = load_scenario("nominal")
    return build_scenario({**base.model_dump(mode="json"), "layout": plant})


def run(
    plant: str, controller: str = "dispatch", ticks: int = TICKS
) -> tuple[dict[str, int], dict[str, int]]:
    """Run one controller on one plant and return counters and carrier waits per agent."""
    scenario = scenario_for(plant)
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts), len(layout.claw_specs()))
    controllers = make_controllers(names, controller, scenario.seeds.controller, layout)
    simulator = Simulator(scenario)
    simulator.reset()
    longest: dict[str, int] = dict.fromkeys(names, 0)
    running: dict[str, int] = dict.fromkeys(names, 0)
    for _ in range(ticks):
        observations = simulator.observations()
        masks = simulator.masks()
        actions = {
            agent: controllers[agent].act(observations[agent], masks[agent], simulator.tick)
            for agent in names
        }
        for agent in names:
            if agent.startswith("claw_"):
                continue
            if actions[agent] == 0 and observations[agent][3] != 0:
                running[agent] += 1
                longest[agent] = max(longest[agent], running[agent])
            else:
                running[agent] = 0
        simulator.step(actions)
    return simulator.counters(), longest


@pytest.mark.parametrize("controller", CONTROLLERS)
@pytest.mark.parametrize("plant", PLANTS)
def test_every_plant_delivers(plant: str, controller: str) -> None:
    counters, _ = run(plant, controller)
    assert counters.get("delivered", 0) >= MIN_DELIVERIES, (
        f"{plant} with {controller} delivered {counters.get('delivered', 0)} boxes in {TICKS} ticks"
    )


@pytest.mark.parametrize("controller", CONTROLLERS)
@pytest.mark.parametrize("plant", PLANTS)
def test_no_amr_waits_while_carrying(plant: str, controller: str) -> None:
    _, longest = run(plant, controller)
    stuck = {agent: ticks for agent, ticks in longest.items() if ticks >= STUCK}
    assert not stuck, f"{plant} with {controller} freezes carriers: {stuck}"


@pytest.mark.parametrize("layout", [DEFAULT_LAYOUT, *PLANT_LAYOUTS.values()])
def test_goal_cells_come_from_the_layout(layout) -> None:
    static = static_map_for(layout)
    assert static.goals == goal_cells(layout)
    assert static.goal_cell("infeed_pick") == layout.infeed_pick
    assert static.goal_cell("staging_pick") == layout.staging_pick
    assert static.goal_cell("shelf_drop") == layout.shelf_drop
    assert static.goal_cell("belt_load") == layout.belt_load


def trace(plant: str, controller: str, ticks: int) -> tuple[dict[str, list[int]], dict]:
    """Actions per agent and the last state, for the busy and pad checks."""
    scenario = scenario_for(plant)
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts), len(layout.claw_specs()))
    controllers = make_controllers(names, controller, scenario.seeds.controller, layout)
    simulator = Simulator(scenario)
    simulator.reset()
    actions_log: dict[str, list[int]] = {name: [] for name in names}
    cells: dict[str, set[tuple[int, int]]] = {name: set() for name in names}
    posts: dict[str, int] = {}
    work: dict[str, int] = {}
    for _ in range(ticks):
        observations = simulator.observations()
        masks = simulator.masks()
        actions = {
            agent: controllers[agent].act(observations[agent], masks[agent], simulator.tick)
            for agent in names
        }
        for agent in names:
            cell = (observations[agent][1], observations[agent][2])
            actions_log[agent].append(actions[agent])
            cells[agent].add(cell)
            if actions[agent] in (5, 6):
                work[agent] = work.get(agent, 0) + 1
            if not agent.startswith("claw_"):
                index = int(agent.split("_", 1)[1])
                static = static_map_for(layout)
                post = post_for(static, index)
                if post is None:
                    continue
                own = {static.goal_cell(post.pickup), static.goal_cell(post.drop)}
                if cell in own:
                    posts[agent] = posts.get(agent, 0) + 1
        simulator.step(actions)
    return actions_log, {
        "cells": cells,
        "posts": posts,
        "work": work,
        "layout": layout,
        "counters": simulator.counters(),
    }


@pytest.mark.parametrize("plant", PLANTS)
def test_every_post_owner_works(plant: str) -> None:
    """An agent with a post is as busy as the floor allows (docs/08 section 2.1).

    The old roster parked most of the crew: four of six robots never moved in a whole shift.
    """
    actions_log, state = trace(plant, "dispatch", TICKS)
    static = static_map_for(state["layout"])
    fleet = len(state["layout"].amr_starts)
    posts = 0
    for index in range(fleet):
        agent = f"amr_{index}"
        if post_for(static, index) is None:
            continue  # the spare crew of a large fleet: no post, no work to do
        posts += 1
        moving = sum(1 for action in actions_log[agent] if action != 0)
        busy = moving + state["posts"].get(agent, 0)
        assert busy >= TICKS // 15, f"{agent} on {plant} was busy only {busy} of {TICKS} ticks"
    worked = sum(1 for value in state["work"].values() if value > 0)
    assert worked >= posts - 1, f"only {worked} of {posts} post owners worked on {plant}"


@pytest.mark.parametrize("plant", ["plant_hub", "plant_express", "plant_mega"])
def test_both_offload_pads_are_used(plant: str) -> None:
    """The second pad is a real platform, not a decoration: robots stand on both."""
    actions_log, state = trace(plant, "dispatch", TICKS)
    del actions_log
    pads = set(state["layout"].shelf_drops())
    visited = set().union(*state["cells"].values())
    assert pads <= visited, f"unused pads on {plant}: {sorted(pads - visited)}"


@pytest.mark.parametrize("plant", PLANTS)
def test_a_plant_cannot_waste_a_whole_crew(plant: str) -> None:
    """No shipped plant runs a crew with more than two robots and no post."""
    layout = layout_for(plant)
    posts = len(stations(static_map_for(layout)))
    assert posts >= len(layout.amr_starts) - 2


@pytest.mark.parametrize("controller", CONTROLLERS)
def test_controllers_are_deterministic(controller: str) -> None:
    first, _ = run("plant_express", controller, 120)
    second, _ = run("plant_express", controller, 120)
    assert first == second
