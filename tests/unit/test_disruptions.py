"""T-DIS-1..8: schedule generation, overlays, injection and labels."""

from __future__ import annotations

from fleetforge.catalogue.entities import EVENT_ELIGIBLE_TARGETS, EVENT_TYPE_NAMES, TARGET_NAMES
from fleetforge.catalogue.targets import TargetSpace
from fleetforge.disruptions import compute_overlays, generate_schedule
from fleetforge.disruptions.injection import (
    REASON_AMR_EXCLUSIVE,
    REASON_BAD_AGENTS,
    REASON_BAD_DURATION,
    REASON_BAD_SEVERITY,
    REASON_BAD_TARGET,
    REASON_BAD_TYPE,
    REASON_OVERLAP,
    inject,
)
from fleetforge.errors import InjectionError
from fleetforge.scenario import load_scenario
from fleetforge.sim import Simulator
from fleetforge.world.events import SOURCE_HUMAN, SOURCE_SCRIPTED, Event


def with_events(scenario_name: str, seed: int):
    return load_scenario(scenario_name, {"seeds": {"events": seed}})


def test_schedule_is_seeded() -> None:
    """T-DIS-1: same seeds give the same schedule; another event seed differs."""
    a = generate_schedule(with_events("compound_conveyor_claw", 5))
    b = generate_schedule(with_events("compound_conveyor_claw", 5))
    c = generate_schedule(with_events("compound_conveyor_claw", 6))
    assert a == b
    assert a != c


def test_schedule_rules_over_many_seeds() -> None:
    """T-DIS-2: eligibility, no overlap, cooldown, concurrency, AMR rule, clipping."""
    for preset in ("compound_conveyor_claw", "shifted_severe"):
        for seed in range(200):
            scenario = with_events(preset, seed)
            events = generate_schedule(scenario)
            horizon = scenario.horizon
            cooldown = scenario.disruptions.cooldown
            for event in events:
                assert event.target in EVENT_ELIGIBLE_TARGETS[event.type]
                assert event.onset >= scenario.disruptions.warmup
                assert 0 <= event.onset < horizon
                assert event.onset < event.end <= horizon
            for i, first in enumerate(events):
                for second in events[i + 1 :]:
                    if first.target != second.target:
                        continue
                    assert (
                        second.onset >= first.end + cooldown or second.end + cooldown <= first.onset
                    ), (preset, seed, first, second)
                    assert not (first.onset < second.end and second.onset < first.end)
                if first.type == 4:
                    for second in events:
                        if second.type != 4 or second.target == first.target:
                            continue
                        assert not (first.onset < second.end and second.onset < first.end)
            for tick in range(scenario.disruptions.warmup, horizon):
                active = sum(1 for event in events if event.onset <= tick < event.end)
                assert active <= scenario.disruptions.max_concurrent


def test_overlay_effects_for_each_type() -> None:
    """T-DIS-3: every event type produces its documented overlay."""
    events = [
        Event(0, 0, 0, 0, 10, 250),
        Event(1, 1, 1, 0, 10, 0),
        Event(2, 2, 2, 0, 10, 400),
        Event(3, 3, 2, 0, 10, 300),
        Event(4, 4, 3, 0, 10, 1000),
        Event(5, 5, 5, 0, 10, 2000),
        Event(6, 6, 6, 0, 10, 1000, agents=5),
    ]
    overlays, speeds = compute_overlays(events, 2)
    assert speeds == [250, 0]
    assert overlays.grasp_fail == 400
    assert overlays.payload_drop == 300
    assert overlays.amr_unavail == 1
    assert overlays.demand_mult == 2000
    assert overlays.sensor_mask == 5


def test_injection_accepted_and_rejected() -> None:
    """T-DIS-4: immediate effect, source and id; every rejection reason; no mutation."""
    sim = Simulator(load_scenario("nominal"))
    before = sim.observations()
    assert before["amr_0"][12] == 0
    event_id = sim.inject_event("sensor_dropout", "sensor", 10, agents=7)
    assert event_id == 10000
    assert sim.observations()["amr_0"][9:20] == [-1] * 11
    event = [e for e in sim.events if e.event_id == event_id][0]
    assert event.source == SOURCE_HUMAN
    assert event.onset == 0 and event.end == 10

    hash_before = sim.state_hash()
    cases = [
        (("nope", "belt_a", 5), REASON_BAD_TYPE),
        (("belt_jam", "claw", 5), REASON_BAD_TARGET),
        (("belt_jam", "belt_a", 0), REASON_BAD_DURATION),
        (("claw_grasp_failure", "claw", 5, 5000), REASON_BAD_SEVERITY),
        (("sensor_dropout", "sensor", 5), REASON_BAD_AGENTS),
        (("sensor_dropout", "sensor", 5, 1000, 9), REASON_BAD_AGENTS),
    ]
    for args, reason in cases:
        try:
            sim.inject_event(*args)
        except InjectionError as exc:
            assert exc.reason == reason, args
        else:
            raise AssertionError(f"{args} should be rejected")
    assert sim.state_hash() == hash_before

    sim.inject_event("belt_jam", "belt_a", 5)
    with pytest_raises(REASON_OVERLAP):
        sim.inject_event("belt_slowdown", "belt_a", 5)
    sim.inject_event("amr_unavailable", "amr_0", 5)
    with pytest_raises(REASON_AMR_EXCLUSIVE):
        sim.inject_event("amr_unavailable", "amr_1", 5)
    assert sim.world.overlays.amr_unavail == 1


class pytest_raises:
    def __init__(self, reason: str) -> None:
        self.reason = reason

    def __enter__(self) -> None:
        return None

    def __exit__(self, exc_type, exc, tb) -> bool:
        assert exc_type is InjectionError, exc_type
        assert exc.reason == self.reason, (exc.reason, self.reason)
        return True


def test_scripted_events_table() -> None:
    """T-DIS-5: recovery_scripted matches docs/06 exactly."""
    events = generate_schedule(load_scenario("recovery_scripted"))
    space = TargetSpace()
    assert [
        (
            event.event_id,
            event.type_name,
            event.target_name(space),
            event.onset,
            event.end,
            event.severity,
        )
        for event in events
    ] == [
        (0, "belt_jam", "belt_b", 150, 175, 0),
        (1, "claw_grasp_failure", "claw", 300, 360, 800),
        (2, "amr_unavailable", "amr_1", 400, 440, 1000),
        (3, "sensor_dropout", "sensor", 450, 470, 1000),
    ]
    assert all(event.source == SOURCE_SCRIPTED for event in events)
    assert events[3].agents == 7


def test_schedule_independent_of_world_and_controllers() -> None:
    """T-DIS-6: generation reads the scenario only."""
    scenario = with_events("single_conveyor", 3)
    first = generate_schedule(scenario)
    second = generate_schedule(scenario)
    assert first == second
    sim = Simulator(scenario)
    for _ in range(20):
        sim.step({"amr_0": 1, "amr_1": 2, "claw_0": 0})
    assert list(sim.events) == first


def test_tier_properties() -> None:
    """T-DIS-7: nominal empty, singles typed, compounds mixed, activity in 8 of 10 seeds."""
    assert generate_schedule(load_scenario("nominal")) == []
    single_types = {
        "single_conveyor": {0, 1},
        "single_claw": {2, 3},
        "single_amr": {4},
        "single_demand": {5},
        "single_sensor": {6},
    }
    for preset, allowed in single_types.items():
        for seed in range(10):
            events = generate_schedule(with_events(preset, seed))
            assert {event.type for event in events} <= allowed
    for preset in ("compound_conveyor_claw", "compound_amr_demand", "shifted_severe"):
        types: set[int] = set()
        for seed in range(10):
            events = generate_schedule(with_events(preset, seed))
            assert events, f"{preset} seed {seed} produced no events"
            types |= {event.type for event in events}
        assert len(types) >= 2
    for preset in (
        "single_conveyor",
        "single_claw",
        "single_amr",
        "single_demand",
        "single_sensor",
    ):
        with_events_count = sum(
            1 for seed in range(10) if generate_schedule(with_events(preset, seed))
        )
        assert with_events_count >= 8, (preset, with_events_count)


def test_event_ids_follow_documentation_order() -> None:
    """T-DIS-8: ids increase with onset, then type, then target."""
    events = generate_schedule(with_events("shifted_severe", 4))
    ordering = [(event.onset, event.type, event.target) for event in events]
    assert ordering == sorted(ordering)
    assert [event.event_id for event in events] == list(range(len(events)))


def test_inject_validates_names() -> None:
    scenario = load_scenario("nominal")
    assert TARGET_NAMES[0] == "belt_a"
    assert EVENT_TYPE_NAMES[0] == "belt_slowdown"
    with pytest_raises(REASON_BAD_TARGET):
        inject(scenario, [], 0, "belt_jam", "demand", 5)
