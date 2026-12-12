"""Black-box agent: the documented Python API (docs/09 section 2)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import Case, run_agent  # noqa: E402

NOOP = {"amr_0": 0, "amr_1": 0, "claw_0": 0}


def scenario(name: str = "nominal", overrides: dict | None = None):
    from fleetforge.scenario import load_scenario

    return load_scenario(name, overrides)


def simulator(name: str = "nominal", overrides: dict | None = None):
    from fleetforge.sim import Simulator

    return Simulator(scenario(name, overrides))


def noop(name: str = "nominal", overrides: dict | None = None):
    from fleetforge.sim import Simulator

    sim = Simulator(scenario(name, overrides))
    sim.reset()
    return sim


def test_hash_is_stable() -> None:
    from fleetforge.scenario import load_scenario

    first = load_scenario("nominal")
    second = load_scenario("nominal")
    assert first.hash() == second.hash(), "same scenario, different hash"
    assert len(first.hash()) == 64, first.hash()


def test_reset_shapes() -> None:
    sim = simulator()
    state = sim.reset()
    assert set(state) == {"observations", "masks", "info"}, sorted(state)
    observations = state["observations"]
    assert sorted(observations) == ["amr_0", "amr_1", "claw_0"], sorted(observations)
    assert len(observations["amr_0"]) == 34, len(observations["amr_0"])
    assert len(observations["claw_0"]) == 28, len(observations["claw_0"])
    for agent, vector in observations.items():
        assert all(isinstance(value, int) for value in vector), agent
    assert sorted(state["masks"]) == ["amr_0", "amr_1", "claw_0"]
    assert state["info"]["backend"] == "py"
    assert sim.tick == 0


def test_determinism_two_simulators() -> None:
    left, right = noop(), noop()
    for _ in range(120):
        left.step(dict(NOOP))
        right.step(dict(NOOP))
    assert left.state_hash() == right.state_hash(), "diverged without any randomness input"
    assert left.privileged_state() == right.privileged_state()


def test_snapshot_restore() -> None:
    sim = noop()
    for _ in range(15):
        sim.step(dict(NOOP))
    snapshot = sim.snapshot()
    before = sim.state_hash()
    for _ in range(15):
        sim.step(dict(NOOP))
    assert sim.state_hash() != before, "15 more ticks changed nothing"
    sim.restore(snapshot)
    assert sim.state_hash() == before, "restore did not reproduce the state"
    assert sim.tick == 15, sim.tick


def test_masks() -> None:
    sim = noop()
    masks = sim.masks()
    assert sorted(masks) == ["amr_0", "amr_1", "claw_0"], sorted(masks)
    assert len(masks["amr_0"]) == 7 and len(masks["claw_0"]) == 3
    assert masks["amr_0"][0] == 1, "NOOP must always be legal"
    assert masks["claw_0"][0] == 1
    assert all(value in (0, 1) for vector in masks.values() for value in vector)


def test_privileged_vector() -> None:
    sim = noop()
    vector = sim.privileged_state()
    assert len(vector) == 54, len(vector)
    assert vector[0] == 0
    for _ in range(5):
        sim.step(dict(NOOP))
    assert sim.privileged_state()[0] == 5
    assert len(sim.privileged_state()) == 54


def test_observation_levels() -> None:
    from fleetforge.sim import Simulator

    for level in (0, 1, 2):
        sim = Simulator(scenario("nominal", {"observation_level": level}))
        observations = sim.reset()["observations"]
        assert len(observations["amr_0"]) == 34, (level, len(observations["amr_0"]))
        assert len(observations["claw_0"]) == 28, (level, len(observations["claw_0"]))
        for _ in range(40):
            sim.step(dict(NOOP))
        again = sim.observe("amr_0")
        assert len(again) == 34
        assert all(isinstance(value, int) for value in again)


def test_injection_rejected() -> None:
    from fleetforge.errors import InjectionError

    sim = noop()
    try:
        sim.inject_event("belt_jam", "claw", 5)
    except InjectionError as exc:
        assert exc.reason == "ineligible_target", exc.reason
    else:
        raise AssertionError("belt_jam on the claw was accepted")


def test_injection_lifecycle() -> None:
    sim = noop()
    event_id = sim.inject_event("belt_jam", "belt_a", 4)
    assert event_id in sim.active_event_ids(), event_id
    event = next(item for item in sim.events if item.event_id == event_id)
    assert event.source == "human", event.source
    for _ in range(4):
        sim.step(dict(NOOP))
    assert event_id not in sim.active_event_ids(), "event outlived its duration"


def test_backends_py_and_auto() -> None:
    from fleetforge.errors import BackendUnavailable
    from fleetforge.sim import Simulator

    left = Simulator(scenario(), "py")
    right = Simulator(scenario(), "auto")
    left.reset()
    right.reset()
    for _ in range(60):
        left.step(dict(NOOP))
        right.step(dict(NOOP))
    assert left.state_hash() == right.state_hash(), "py and auto disagree"
    try:
        Simulator(scenario(), "native").reset()
    except BackendUnavailable:
        pass
    else:
        raise AssertionError("native backend ran although the engine has no rules yet")


def test_truncation() -> None:
    sim = noop("nominal", {"horizon": 100})
    result = None
    for _ in range(100):
        result = sim.step(dict(NOOP))
    assert result is not None and result.truncated is True, "episode did not truncate"
    assert sim.tick == 100, sim.tick


def test_scripted_disruptions_deterministic() -> None:
    left = noop("recovery_scripted")
    right = noop("recovery_scripted")
    hashes = []
    for _ in range(320):
        left.step(dict(NOOP))
        right.step(dict(NOOP))
        hashes.append(left.state_hash())
        assert left.state_hash() == right.state_hash(), "scripted events diverged"
    assert len(set(hashes)) > 100, "state barely changed"
    assert [event.event_id for event in left.events] == [event.event_id for event in right.events]
    assert any(event.source != "human" for event in left.events), "no scripted event fired"


def test_run_episode_public_api() -> None:
    from fleetforge.runner import run_episode

    result = run_episode(scenario("nominal", {"horizon": 200}), "fixed_roles")
    assert result.ticks == 200, result.ticks
    assert result.path is None
    assert result.counters["arrivals"] >= 0
    assert result.counters["delivered"] >= 0


CASES = [
    Case("core-01", "scenario", "scenario hash is stable", test_hash_is_stable),
    Case("core-02", "observation", "reset returns integer observations", test_reset_shapes),
    Case("core-03", "world", "two simulators stay identical", test_determinism_two_simulators),
    Case("core-04", "world", "snapshot restores state and tick", test_snapshot_restore),
    Case("core-05", "controllers", "action masks are legal and dense", test_masks),
    Case("core-06", "observation", "privileged vector is 54 long", test_privileged_vector),
    Case("core-07", "observation", "all observation levels keep shapes", test_observation_levels),
    Case("core-08", "disruptions", "ineligible injection is refused", test_injection_rejected),
    Case("core-09", "disruptions", "injection starts and expires", test_injection_lifecycle),
    Case("core-10", "native", "py and auto match, native is gated", test_backends_py_and_auto),
    Case("core-11", "dynamics", "episode truncates at the horizon", test_truncation),
    Case("core-12", "disruptions", "scripted faults are deterministic", test_scripted_disruptions_deterministic),
    Case("core-13", "controllers", "runner delivers with fixed_roles", test_run_episode_public_api),
]

if __name__ == "__main__":
    sys.exit(run_agent("backend_core", "Public Python API", CASES))
