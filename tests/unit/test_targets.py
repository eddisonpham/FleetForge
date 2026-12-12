"""T-DIS-9..12: the event target space follows the layout (decision D-037)."""

from __future__ import annotations

import pytest

from fleetforge.catalogue.entities import (
    EVENT_ELIGIBLE_TARGETS,
    STAGE_ROOT_BY_TARGET,
    TARGET_NAMES,
)
from fleetforge.catalogue.targets import DEFAULT_SPACE, TargetSpace, UnknownTarget
from fleetforge.disruptions import generate_schedule
from fleetforge.errors import InjectionError, ScenarioError
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.models import Scenario
from fleetforge.scenario.presets import load_scenario
from fleetforge.scenario.validation import validate_cross_fields
from fleetforge.sim.simulator import Simulator


def plant_scenario(name: str) -> Scenario:
    """The nominal scenario on another registered plant layout."""
    scenario = load_scenario("nominal").model_copy(update={"layout": name})
    validate_cross_fields(scenario)
    return scenario


def test_the_default_space_is_todays_numbering() -> None:
    """T-DIS-9: two lines and two AMRs give exactly the documented 0..6."""
    assert DEFAULT_SPACE.size == 7
    assert DEFAULT_SPACE.line_names() == ("belt_a", "belt_b")
    assert TARGET_NAMES == ("belt_a", "belt_b", "claw", "amr_0", "amr_1", "demand", "sensor")
    assert EVENT_ELIGIBLE_TARGETS[2] == (2,)
    assert EVENT_ELIGIBLE_TARGETS[4] == (3, 4)
    assert STAGE_ROOT_BY_TARGET[5] == (0,)
    assert DEFAULT_SPACE.name(3) == "amr_0"
    assert DEFAULT_SPACE.name(6) == "sensor"


def test_a_longer_chain_pushes_the_other_targets_up() -> None:
    """T-DIS-10: every line, then the claw, the AMRs, demand and sensor."""
    space = TargetSpace(belt_count=3, amr_count=5)
    assert space.size == 11
    assert space.claw == 3
    assert space.amr_target(0) == 4
    assert space.amr_target(4) == 8
    assert space.demand == 9
    assert space.sensor == 10
    assert space.line_names() == ("belt_0", "belt_1", "belt_2")
    assert space.eligible(0) == (0, 1, 2)
    assert space.eligible(4) == (4, 5, 6, 7, 8)


def test_names_round_trip_for_every_space() -> None:
    for space in (TargetSpace(1, 1), TargetSpace(2, 2), TargetSpace(4, 6), TargetSpace(3, 5)):
        for index in range(space.size):
            assert space.index(space.name(index)) == index, (space, index)
        assert space.eligible(5) == (space.demand,)
        assert space.eligible(6) == (space.sensor,)


def test_line_aliases_address_the_chain_ends() -> None:
    space = TargetSpace(4, 6)
    assert space.index("belt_a") == 0
    assert space.index("belt_b") == 3
    assert space.index("belt_0") == 0
    assert space.index("belt_3") == 3
    for name in ("belt_4", "amr_6", "sensor_1", "nope"):
        with pytest.raises(UnknownTarget):
            space.index(name)


def test_a_single_line_layout_has_one_conveyor_target() -> None:
    space = TargetSpace(1, 2)
    assert space.line_names() == ("belt_0",)
    assert space.claw == 1
    assert space.eligible(0) == (0,)
    assert space.index("belt_a") == 0 and space.index("belt_b") == 0


def test_stage_roots_follow_the_new_indices() -> None:
    space = TargetSpace(3, 5)
    assert space.roots(2) == (1,)
    assert space.roots(3) == (2,)
    assert space.roots(4) == (0, 3)
    assert space.roots(9) == (0,)
    assert space.roots(10) == ()


def test_a_human_fault_reaches_the_third_line() -> None:
    """T-DIS-11: injecting on line 2 slows line 2 only."""
    simulator = Simulator(plant_scenario("plant_l_shape"))
    assert len(simulator.world.belts) == 3
    simulator.inject_event("belt_slowdown", "belt_2", 10, 500)
    assert [belt.speed for belt in simulator.world.belts] == [1000, 1000, 500]
    alias = Simulator(plant_scenario("plant_l_shape"))
    alias.inject_event("belt_jam", "belt_b", 10)
    assert [belt.speed for belt in alias.world.belts] == [1000, 1000, 0]


def test_an_unknown_line_is_rejected() -> None:
    simulator = Simulator(plant_scenario("plant_l_shape"))
    with pytest.raises(InjectionError) as caught:
        simulator.inject_event("belt_jam", "belt_3", 10)
    assert caught.value.reason == "ineligible_target"
    with pytest.raises(InjectionError):
        simulator.inject_event("belt_jam", "amr_0", 10)


def test_generated_events_use_the_layout_space() -> None:
    scenario = plant_scenario("plant_l_shape")
    space = layout_for(scenario.layout).target_space()
    for seed in range(6):
        instance = scenario.model_copy(
            update={"seeds": scenario.seeds.model_copy(update={"events": seed})}
        )
        for event in generate_schedule(instance):
            assert event.target < space.size
            assert event.target in space.eligible(event.type)


def test_a_scripted_event_on_a_missing_line_is_rejected() -> None:
    raw = plant_scenario("plant_l_shape").model_dump()
    raw["disruptions"]["scripted"] = [
        {"type": "belt_jam", "target": "belt_9", "onset": 10, "duration": 5}
    ]
    with pytest.raises(ScenarioError):
        validate_cross_fields(Scenario.model_validate(raw))
