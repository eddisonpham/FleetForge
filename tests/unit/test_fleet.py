"""Variable fleet size (D-022, D-028): fleets of four and six run and hash deterministically."""

from __future__ import annotations

from dataclasses import replace

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, layout_for, register_layout
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.sim.simulator import Simulator
from fleetforge.world.privileged import vector_length


def fleet_scenario(count: int):
    starts = ((2, 7), (16, 7), (2, 9), (16, 9), (2, 10), (16, 10))
    layout = replace(DEFAULT_LAYOUT, id=f"fleet{count}", amr_starts=starts[:count])
    layout_id = register_layout(layout)
    raw = load_scenario("nominal").model_dump(mode="json")
    raw.update({"horizon": 120, "layout": layout_id})
    return build_scenario(raw)


def run(scenario) -> tuple[list[str], int, list[str]]:
    names = agent_names(len(layout_for(scenario.layout).amr_starts))
    controllers = make_controllers(
        names, "fixed_roles", scenario.seeds.controller, layout_for(scenario.layout)
    )
    sim = Simulator(scenario)
    sim.reset()
    hashes = []
    for _ in range(30):
        observations = sim.observations()
        masks = sim.masks()
        actions = {
            agent: controllers[agent].act(observations[agent], masks[agent], sim.tick)
            for agent in names
        }
        sim.step(actions)
        hashes.append(sim.state_hash())
    return list(sim.observations()), len(sim.privileged_state()), hashes


def test_four_amr_fleet_is_deterministic() -> None:
    scenario = fleet_scenario(4)
    observed, state_length, hashes = run(scenario)
    assert observed == list(agent_names(4))
    assert state_length == vector_length(2, 4)
    assert run(scenario)[2] == hashes


def test_six_amr_fleet_is_deterministic() -> None:
    scenario = fleet_scenario(6)
    observed, state_length, hashes = run(scenario)
    assert observed == list(agent_names(6))
    assert state_length == vector_length(2, 6)
    assert run(scenario)[2] == hashes


def test_layout_limits_the_fleet_to_six() -> None:
    from fleetforge.errors import ScenarioError
    from fleetforge.scenario.layouts import validate_layout

    layout = replace(
        DEFAULT_LAYOUT,
        amr_starts=((2, 7), (16, 7), (2, 9), (16, 9), (2, 10), (16, 10), (10, 10)),
    )
    try:
        validate_layout(layout)
    except ScenarioError:
        return
    raise AssertionError("seven AMR starts must be rejected")
