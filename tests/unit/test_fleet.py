"""Variable fleet size (D-022): four AMRs run, observe and hash deterministically."""

from __future__ import annotations

from dataclasses import replace

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, layout_for, register_layout
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.sim.simulator import Simulator


def four_amr_scenario():
    layout = replace(
        DEFAULT_LAYOUT,
        id="fleet4",
        amr_starts=((2, 7), (16, 7), (2, 9), (16, 9)),
    )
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
    scenario = four_amr_scenario()
    observed, state_length, hashes = run(scenario)
    assert observed == list(agent_names(4))
    assert state_length == 61
    assert run(scenario)[2] == hashes


def test_layout_limits_the_fleet_to_four() -> None:
    from fleetforge.errors import ScenarioError
    from fleetforge.scenario.layouts import validate_layout

    layout = replace(
        DEFAULT_LAYOUT,
        amr_starts=((2, 7), (16, 7), (2, 9), (16, 9), (2, 10)),
    )
    try:
        validate_layout(layout)
    except ScenarioError:
        return
    raise AssertionError("five AMR starts must be rejected")
