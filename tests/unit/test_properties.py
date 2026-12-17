"""Property-based invariants: layout round trips, snapshots and joint AMR resolution."""

from __future__ import annotations

from dataclasses import replace

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from pytest import mark

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.registry import make_controllers
from fleetforge.dynamics.amr import resolve_amrs
from fleetforge.scenario.layout_payload import layout_from_dict, layout_to_dict
from fleetforge.scenario.layouts import DEFAULT_LAYOUT, layout_for
from fleetforge.scenario.plants import PLANT_LAYOUTS
from fleetforge.scenario.presets import load_scenario
from fleetforge.sim.simulator import Simulator
from fleetforge.world.build import world_for_layout

PLANTS = sorted(PLANT_LAYOUTS)
FAST = settings(
    max_examples=20,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
STARTS = ((5, 6), (5, 7), (5, 8), (6, 7), (6, 6))


@mark.parametrize("plant", PLANTS)
@mark.parametrize("mode", ["sequential", "simultaneous"])
def test_plant_layout_payload_round_trip(plant: str, mode: str) -> None:
    layout = replace(PLANT_LAYOUTS[plant], amr_resolution=mode)
    payload = layout_to_dict(layout)
    assert layout_to_dict(layout_from_dict(payload)) == payload


@FAST
@given(
    st.sampled_from(PLANTS),
    st.sampled_from(["sequential", "simultaneous"]),
    st.data(),
)
def test_layout_round_trip_survives_prop_mutations(
    plant: str, mode: str, data: st.DataObject
) -> None:
    base = PLANT_LAYOUTS[plant]
    keep = data.draw(st.lists(st.booleans(), min_size=len(base.props), max_size=len(base.props)))
    props = tuple(prop for prop, flag in zip(base.props, keep, strict=True) if flag)
    layout = replace(base, props=props, amr_resolution=mode)
    payload = layout_to_dict(layout)
    assert layout_to_dict(layout_from_dict(payload)) == payload


def _step(simulator: Simulator, controllers: dict[str, object], ticks: int) -> None:
    names = agent_names(len(simulator.world.amrs), len(simulator.world.claws))
    for _ in range(ticks):
        observations = simulator.observations()
        masks = simulator.masks()
        actions = {
            agent: controllers[agent].act(  # type: ignore[attr-defined]
                observations[agent], masks[agent], simulator.tick
            )
            for agent in names
        }
        simulator.step(actions)


@FAST
@given(
    st.integers(min_value=0, max_value=100_000),
    st.integers(min_value=1, max_value=6),
    st.integers(min_value=1, max_value=5),
)
def test_snapshot_restore_is_exact(seed: int, before: int, after: int) -> None:
    scenario = load_scenario(
        "nominal",
        {
            "seeds": {
                "world": seed,
                "events": seed,
                "sensor": seed,
                "controller": seed,
            }
        },
    )
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts), len(layout.claw_specs()))
    controllers = make_controllers(names, "random_valid", seed, layout)
    simulator = Simulator(scenario)
    simulator.reset()
    _step(simulator, controllers, before)
    snapshot = simulator.snapshot()
    expected = simulator.state_hash()
    expected_privileged = simulator.privileged_state()
    expected_observations = simulator.observations()
    _step(simulator, controllers, after)
    continued = simulator.state_hash()

    restored = Simulator(scenario)
    restored.restore(snapshot)
    assert restored.state_hash() == expected
    assert restored.privileged_state() == expected_privileged
    assert restored.observations() == expected_observations
    _step(restored, controllers, after)
    assert restored.state_hash() == continued


@FAST
@given(
    st.sampled_from(["sequential", "simultaneous"]),
    st.data(),
)
def test_resolve_amrs_keeps_robots_apart_and_deterministic(mode: str, data: st.DataObject) -> None:
    count = data.draw(st.integers(min_value=1, max_value=5))
    ticks = data.draw(
        st.lists(
            st.lists(st.integers(min_value=0, max_value=4), min_size=count, max_size=count),
            min_size=1,
            max_size=8,
        )
    )
    layout = replace(DEFAULT_LAYOUT, amr_starts=STARTS[:count], amr_resolution=mode)
    first = world_for_layout(layout)
    second = world_for_layout(layout)
    for actions in ticks:
        resolve_amrs(first, actions)
        resolve_amrs(second, actions)
        positions = [(amr.x, amr.y) for amr in first.amrs]
        assert len(set(positions)) == count
        assert all(layout.standable(*cell) for cell in positions)
        assert positions == [(amr.x, amr.y) for amr in second.amrs]
        assert first.counters.blocked_moves == second.counters.blocked_moves
