"""pibt beats dispatch on deliveries per 600 ticks on the simultaneous plants (docs/08)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import LAYOUTS, layout_for
from fleetforge.scenario.plants import PLANT_LAYOUTS
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.sim.simulator import Simulator

TICKS = 600
PLANTS = ("plant_hub", "plant_express", "plant_mega")


def _deliveries(plant: str, layout_id: str, controller: str) -> int:
    scenario = build_scenario(
        {**load_scenario("nominal").model_dump(mode="json"), "layout": layout_id}
    )
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts), len(layout.claw_specs()))
    controllers = make_controllers(names, controller, scenario.seeds.controller, layout)
    simulator = Simulator(scenario)
    simulator.reset()
    for _ in range(TICKS):
        observations = simulator.observations()
        masks = simulator.masks()
        actions = {
            agent: controllers[agent].act(observations[agent], masks[agent], simulator.tick)
            for agent in names
        }
        simulator.step(actions)
    return int(simulator.counters().get("delivered", 0))


@pytest.mark.slow
@pytest.mark.parametrize("plant", PLANTS)
def test_pibt_beats_dispatch_on_a_simultaneous_floor(plant: str) -> None:
    sim_id = f"{plant}_pibt_compare"
    LAYOUTS[sim_id] = replace(PLANT_LAYOUTS[plant], id=sim_id, amr_resolution="simultaneous")
    pibt = _deliveries(plant, sim_id, "pibt")
    dispatch = _deliveries(plant, plant, "dispatch")
    assert pibt > dispatch, f"{plant}: pibt {pibt} did not beat dispatch {dispatch}"
