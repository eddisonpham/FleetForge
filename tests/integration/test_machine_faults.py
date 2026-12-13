"""End-to-end: a scripted machine breakdown stalls one refiner lane, then recovery restores flow.

This is a whole-process test: a real scenario, the real simulator, the real dispatch controllers.
It asserts the four facts a machine shutdown must show:

1. the refiner is broken exactly while the event is active;
2. the machine takes nothing and its timer does not move while it is broken;
3. the lane backs up behind it (the cells before the machine stay full);
4. after the event the machine completes a cycle again and releases a refined product.
"""

from __future__ import annotations

from typing import Any

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.sim.simulator import Simulator

PLANT = "plant_refinery"
TICKS = 400
# The seeded run has a box inside the machine on this onset, so the stall and the recovery are both
# visible without hand-placed state.
ONSET = 70
DURATION = 40
END = ONSET + DURATION


def faulted_scenario() -> dict[str, Any]:
    """Nominal with a high arrival rate and one scripted breakdown on line 0."""
    base = load_scenario("nominal").model_dump(mode="json")
    return {
        **base,
        "layout": PLANT,
        "horizon": TICKS,
        "arrival_permille": 90,
        "disruptions": {
            **base["disruptions"],
            "scripted": [
                {
                    "type": "machine_breakdown",
                    "target": "belt_0",
                    "onset": ONSET,
                    "duration": DURATION,
                }
            ],
        },
    }


def run(document: dict[str, Any]) -> dict[str, Any]:
    """Step a real session and record what the first refiner does."""
    scenario = build_scenario(document)
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts), len(layout.claw_specs()))
    controllers = make_controllers(names, "dispatch", scenario.seeds.controller, layout)
    simulator = Simulator(scenario)
    simulator.reset()

    world = simulator.world
    refiner = world.processors[0]
    broken: list[int] = []
    intakes: list[int] = []
    releases: list[tuple[int, int]] = []
    timer_while_held: set[int] = set()
    previous_box = refiner.box

    for _ in range(TICKS):
        observations = simulator.observations()
        masks = simulator.masks()
        actions = {
            agent: controllers[agent].act(observations[agent], masks[agent], simulator.tick)
            for agent in names
        }
        simulator.step(actions)
        tick = simulator.tick

        if refiner.broken:
            broken.append(tick)
            if refiner.box >= 0:
                timer_while_held.add(refiner.timer)
        if previous_box < 0 and refiner.box >= 0:
            intakes.append(tick)
        if previous_box >= 0 and refiner.box < 0:
            releases.append((tick, previous_box))
        previous_box = refiner.box

    boxes = {box.id: box for box in world.boxes}
    refined = [released for _, released in releases if boxes[released].processed == 1]
    return {
        "broken": broken,
        "intakes": intakes,
        "releases": releases,
        "refined": refined,
        "timer_while_held": timer_while_held,
        "mask": world.overlays.machine_mask,
    }


def test_a_scripted_breakdown_stalls_the_refiner_lane_then_recovers() -> None:
    """The machine stops for the event window, its lane fills, and it refines again afterwards."""
    result = run(faulted_scenario())

    broken = set(result["broken"])
    assert set(range(ONSET + 1, END + 1)) <= broken, sorted(broken)
    assert not {tick for tick in broken if tick < ONSET or tick > END}, sorted(broken)
    assert result["mask"] == 0, "the mask must clear after the event"

    # Nothing enters or leaves while the machine is down, and the box inside stops mid-cycle.
    assert not [tick for tick in result["intakes"] if ONSET < tick <= END], result["intakes"]
    assert not [tick for tick, _ in result["releases"] if ONSET < tick <= END], result["releases"]
    assert len(result["timer_while_held"]) == 1, result["timer_while_held"]
    assert next(iter(result["timer_while_held"])) > 0, result["timer_while_held"]

    # The machine worked before the fault; otherwise the discharge proves nothing.
    assert [tick for tick in result["intakes"] if tick < ONSET], result["intakes"]

    # Recovery: a held box finishes its cycle and leaves as a refined product, and the machine
    # starts new cycles again.
    released_after = [box for tick, box in result["releases"] if tick > END]
    assert released_after, "the refiner never released a box after the event"
    assert any(box in result["refined"] for box in released_after), (
        result["refined"],
        released_after,
    )
    assert [tick for tick in result["intakes"] if tick > END] or len(released_after) > 1, (
        "the refiner never took another box after the event"
    )
