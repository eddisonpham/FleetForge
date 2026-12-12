"""Liveness of the built-in plants (docs/12 T-CTL-7).

Conservation checks pass on a frozen floor: boxes are still on belts, in staging or in a claw,
so a plant that delivers nothing looks healthy. These tests assert flow and progress instead.
"""

from __future__ import annotations

import pytest

from fleetforge.catalogue.entities import agent_names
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
# A delivered product needs two raw boxes, so the finished-goods rate is about half the
# raw-material rate the same plants reached before the assembler (D-044).
MIN_DELIVERIES = TICKS // 40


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
    names = agent_names(len(layout.amr_starts))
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
            if agent == "claw_0":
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


@pytest.mark.parametrize("controller", CONTROLLERS)
def test_controllers_are_deterministic(controller: str) -> None:
    first, _ = run("plant_serpentine", controller, 120)
    second, _ = run("plant_serpentine", controller, 120)
    assert first == second
