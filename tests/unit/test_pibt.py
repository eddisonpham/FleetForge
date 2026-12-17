"""The pibt controller: cooperative movement on simultaneous floors (docs/08)."""

from __future__ import annotations

from dataclasses import replace

from fleetforge.catalogue.entities import AMR_DOWN, agent_names
from fleetforge.controllers.base import static_map_for
from fleetforge.controllers.pibt import AVOID_TICKS, Pibt
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, LAYOUTS, layout_for
from fleetforge.scenario.plants import PLANT_LAYOUTS
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.sim.simulator import Simulator

SIMULTANEOUS = replace(DEFAULT_LAYOUT, amr_resolution="simultaneous")


def _obs(x: int, y: int, carrying: int = 0) -> list[int]:
    return [0, x, y, carrying, 0, 0, 0, 0, 0, *([0] * 25)]


def test_a_refused_move_is_remembered_and_avoided() -> None:
    static = static_map_for(SIMULTANEOUS)
    controller = Pibt("amr_0", static, 0)
    controller.last_pos = (5, 6)
    controller.last_action = AMR_DOWN
    action = controller.act(_obs(5, 6), [True] * 7, 10)
    assert (5, 7) in controller.avoid
    assert action != AMR_DOWN


def test_avoidance_expires_after_the_window() -> None:
    static = static_map_for(SIMULTANEOUS)
    controller = Pibt("amr_0", static, 0)
    controller.avoid[(5, 7)] = 10 + AVOID_TICKS
    controller.act(_obs(5, 6), [True] * 7, 10 + AVOID_TICKS)
    assert (5, 7) not in controller.avoid


def test_reset_clears_avoidance_memory() -> None:
    static = static_map_for(SIMULTANEOUS)
    controller = Pibt("amr_0", static, 0)
    controller.avoid[(5, 7)] = 100
    controller.last_pos = (5, 6)
    controller.last_action = AMR_DOWN
    controller.reset()
    assert controller.avoid == {}
    assert controller.last_pos is None
    assert controller.last_action == 0


def test_pibt_is_deterministic_and_mask_valid_on_a_simultaneous_plant() -> None:
    sim_id = "plant_hub_pibt_test"
    LAYOUTS[sim_id] = replace(PLANT_LAYOUTS["plant_hub"], id=sim_id, amr_resolution="simultaneous")
    scenario = build_scenario(
        {**load_scenario("nominal").model_dump(mode="json"), "layout": sim_id}
    )
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts), len(layout.claw_specs()))

    def run() -> tuple[dict[str, int], list[list[int]]]:
        controllers = make_controllers(names, "pibt", scenario.seeds.controller, layout)
        simulator = Simulator(scenario)
        simulator.reset()
        log: list[list[int]] = []
        for _ in range(120):
            observations = simulator.observations()
            masks = simulator.masks()
            actions = {
                agent: controllers[agent].act(observations[agent], masks[agent], simulator.tick)
                for agent in names
            }
            log.append([actions[agent] for agent in names])
            simulator.step(actions)
        return simulator.counters(), log

    first, first_log = run()
    second, second_log = run()
    assert first == second
    assert first_log == second_log
    assert first.get("invalid_actions", 0) == 0
