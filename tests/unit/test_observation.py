"""T-OBS-1..7: layouts, levels, delay, dropout and leakage."""

from __future__ import annotations

from tests.helpers import add_belt_box, add_infeed_box, add_staging_box, base_world

from fleetforge.catalogue.entities import CLAW_HOLDING, STATUS_CARRIED
from fleetforge.observation import (
    AMR_FIELDS,
    AMR_OBS_LENGTH,
    CLAW_FIELDS,
    CLAW_OBS_LENGTH,
    History,
    build_observation,
    build_observations,
    remote_snapshot,
)
from fleetforge.observation.builders import MISSING
from fleetforge.rng import STREAM_SENSOR, draw_mod
from fleetforge.scenario import load_scenario
from fleetforge.sim import Simulator
from fleetforge.world.events import Event

LEVEL1 = load_scenario("nominal")
LEVEL2 = load_scenario("nominal", {"observation_level": 2})
LEVEL0 = load_scenario("nominal", {"observation_level": 0})


def world_with_content():
    world = base_world()
    add_infeed_box(world, 2)
    add_belt_box(world, "belt_a", 0)
    add_belt_box(world, "belt_b", 4)
    world.claw.phase = CLAW_HOLDING
    world.claw.held_box = 99
    add_staging_box(world, 1)
    world.counters.delivered = 3
    return world


def test_layout_lengths_and_names() -> None:
    """T-OBS-1: 34 and 28 long layouts with the documented field names."""
    assert len(AMR_FIELDS) == AMR_OBS_LENGTH == 34
    assert len(CLAW_FIELDS) == CLAW_OBS_LENGTH == 28
    assert AMR_FIELDS[:3] == ("tick_permille", "own_x", "own_y")
    assert AMR_FIELDS[9:12] == ("peer_x", "peer_y", "peer_carrying")
    assert CLAW_FIELDS[1:4] == ("claw_phase", "claw_timer", "holding")
    assert AMR_FIELDS[20] == "fault_flag_0"
    assert CLAW_FIELDS[27] == "fault_severity_6"


def test_level_one_values_on_hand_built_world() -> None:
    """T-OBS-1: every field of a known world at level 1."""
    world = world_with_content()
    world.claw.held_box = -1
    world.claw.phase = 0
    history = History()
    history.push(0, remote_snapshot(world))
    obs = build_observations(world, LEVEL1, history, 0, [])
    amr0 = obs["amr_0"]
    assert len(amr0) == 34
    assert amr0[0] == 0
    assert amr0[1:5] == [2, 7, 0, 0]
    assert amr0[5:9] == [0, 0, 0, 0]
    assert amr0[9:20] == [16, 7, 0, 2, 2, 1, 0, 1, 1, 0, 3]
    assert amr0[20:] == [0] * 14
    claw = obs["claw_0"]
    assert claw[1] == 0 and claw[2] == 0 and claw[3] == 0 and claw[4] == 1
    assert claw[5:14] == [1, 2, 1, 1, 2, 2, 7, 16, 7]


def test_oracle_block_levels() -> None:
    """T-OBS-2: oracle only at level 0; own_unavailable at every level."""
    world = base_world()
    world.overlays.amr_unavail = 1
    history = History()
    history.push(0, remote_snapshot(world))
    event = Event(event_id=0, type=1, target=0, onset=0, end=10, severity=0)
    active = [event]
    obs0 = build_observations(world, LEVEL0, history, 0, active)
    obs1 = build_observations(world, LEVEL1, history, 0, active)
    obs2 = build_observations(world, LEVEL2, history, 0, active)
    assert obs0["amr_0"][20] == 1 and obs0["amr_0"][27] == 0
    assert obs0["amr_0"][4] == 1
    assert obs1["amr_0"][20:] == [0] * 14
    assert obs2["amr_0"][20:] == [0] * 14
    assert obs1["amr_0"][4] == 1
    assert obs0["claw_0"][14] == 1 and obs0["claw_0"][21] == 0


def test_no_leakage_from_privileged_fields() -> None:
    """T-OBS-3: perturbing fields outside the layout never changes O1 or O2."""
    world = world_with_content()
    history = History()
    history.push(0, remote_snapshot(world))
    baseline1 = build_observations(world, LEVEL1, history, 7, [])
    baseline2 = build_observations(world, LEVEL2, history, 7, [])
    world.belts[0].progress = 1999
    world.boxes[0].arrival_tick = 42
    world.boxes[0].delivered_tick = -1
    world.counters.exit_supply = 77
    world.counters.invalid_actions = 5
    world.tick = world.tick
    assert build_observations(world, LEVEL1, history, 7, []) == baseline1
    assert build_observations(world, LEVEL2, history, 7, []) == baseline2


def test_level_two_delay_uses_tick_minus_three() -> None:
    """T-OBS-4: remote fields come from tick t-3, local fields from t."""
    world = base_world()
    history = History()
    for tick in range(6):
        snapshot = list(remote_snapshot(world))
        snapshot[0] = tick
        history.push(tick, tuple(snapshot))
    world.tick = 5
    add_infeed_box(world, 3)
    obs = build_observation(world, LEVEL2, "amr_0", history, 0, [])
    field = 12
    dropped = draw_mod(0, STREAM_SENSOR, 1000, 0, field, 5) < 100
    assert obs[12] == (MISSING if dropped else 2)
    assert obs[1] == 2 and obs[2] == 7


def test_level_two_missing_rate() -> None:
    """T-OBS-5: about 100 permille of remote fields are missing at level 2."""
    world = base_world()
    history = History()
    history.push(0, remote_snapshot(world))
    missing = 0
    total = 0
    for tick in range(200):
        world.tick = tick
        history.push(tick, remote_snapshot(world))
        obs = build_observations(world, LEVEL2, history, 11, [])
        for agent in ("amr_0", "amr_1"):
            remote = obs[agent][9:20]
            missing += sum(1 for value in remote if value == MISSING)
            total += len(remote)
        claw_remote = obs["claw_0"][5:14]
        missing += sum(1 for value in claw_remote if value == MISSING)
        total += len(claw_remote)
        if len(history.entries) > 4:
            history.entries.pop(0)
    rate = missing / total
    assert 0.07 < rate < 0.13, rate


def test_sensor_dropout_affects_only_that_agent() -> None:
    """T-OBS-6: a dropout blanks exactly the covered agent's remote fields."""
    world = world_with_content()
    world.overlays.sensor_mask = 1
    history = History()
    history.push(0, remote_snapshot(world))
    obs1 = build_observations(world, LEVEL1, history, 0, [])
    assert obs1["amr_0"][9:20] == [MISSING] * 11
    assert obs1["amr_0"][1] == 2
    assert obs1["amr_1"][9:20] != [MISSING] * 11
    assert obs1["claw_0"][5:14] != [MISSING] * 9
    obs0 = build_observations(world, LEVEL0, history, 0, [])
    assert obs0["amr_0"][9:20] != [MISSING] * 11
    obs2 = build_observations(world, LEVEL2, history, 0, [])
    assert obs2["amr_0"][9:20] == [MISSING] * 11


def test_snapshot_restore_preserves_history() -> None:
    """T-OBS-7: observations after restore match the original run at level 2."""
    scenario = load_scenario("nominal", {"observation_level": 2})
    sim = Simulator(scenario)
    actions = {"amr_0": 0, "amr_1": 0, "claw_0": 0}
    for _ in range(6):
        sim.step(actions)
    snapshot = sim.snapshot()
    first = []
    for _ in range(6):
        sim.step(actions)
        first.append(sim.observations())
    sim.restore(snapshot)
    second = []
    for _ in range(6):
        sim.step(actions)
        second.append(sim.observations())
    assert first == second


def test_own_carrying_encoding() -> None:
    world = base_world()
    box_id = add_infeed_box(world, 1)[0]
    world.amrs[0].carrying = box_id
    world.box(box_id).status = STATUS_CARRIED
    history = History()
    history.push(0, remote_snapshot(world))
    obs = build_observations(world, LEVEL1, history, 0, [])
    assert obs["amr_0"][3] == 1
    world.box(box_id).processed = 1
    history = History()
    history.push(0, remote_snapshot(world))
    assert build_observations(world, LEVEL1, history, 0, [])["amr_0"][3] == 2
