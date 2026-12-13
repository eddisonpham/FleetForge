"""T-WLD-1/2/3/4: initial world, hash, snapshot and invariants."""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Any

import pytest
from tests.helpers import add_belt_box, add_everything_world, add_infeed_box, base_world

from fleetforge.catalogue.entities import INFEED_CAPACITY
from fleetforge.scenario import load_scenario
from fleetforge.world import (
    VECTOR_LENGTH,
    canonical_state,
    check_invariants,
    privileged_vector,
    snapshot_world,
    state_hash,
)
from fleetforge.world.build import build_initial_world
from fleetforge.world.privileged import BELT_COUNT_INDEX, amr_offset, vector_length


def test_initial_world_matches_spec() -> None:
    """T-WLD-1: positions, empties, counters and overlays of docs/04 section 2."""
    world = build_initial_world(load_scenario("nominal"))
    assert world.tick == 0
    assert [(amr.x, amr.y, amr.carrying) for amr in world.amrs] == [
        (2, 7, -1),
        (16, 7, -1),
    ]
    assert world.infeed == [] and world.staging == [] and world.boxes == []
    assert [belt.slots for belt in world.belts] == [[-1] * 5, [-1] * 5]
    assert [belt.speed for belt in world.belts] == [1000, 1000]
    assert (world.claw.phase, world.claw.timer, world.claw.held_box) == (0, 0, -1)
    assert world.counters.as_dict() == dict.fromkeys(world.counters.as_dict(), 0)
    assert (
        world.overlays.grasp_fail,
        world.overlays.payload_drop,
        world.overlays.amr_unavail,
        world.overlays.demand_mult,
        world.overlays.sensor_mask,
    ) == (0, 0, 0, 1000, 0)
    assert check_invariants(world) == []


def test_hash_stable_across_processes() -> None:
    """T-WLD-2: identical hash under different PYTHONHASHSEED values."""
    world = add_everything_world()
    expected = state_hash(world)
    script = (
        "from tests.helpers import add_everything_world\n"
        "from fleetforge.world import state_hash\n"
        "print(state_hash(add_everything_world()))"
    )
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    outputs = set()
    for seed in ("0", "1", "2"):
        env = dict(os.environ, PYTHONHASHSEED=seed, PYTHONPATH=os.path.join(root, "src"))
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            env=env,
            cwd=root,
            check=True,
        )
        outputs.add(result.stdout.strip())
    assert outputs == {expected}


def _leaves(obj: Any, path: tuple[str, ...] = ()) -> list[tuple[tuple[str, ...], int]]:
    found: list[tuple[tuple[str, ...], int]] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            found.extend(_leaves(value, (*path, str(key))))
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            found.extend(_leaves(value, (*path, str(index))))
    else:
        found.append((path, int(obj)))
    return found


def test_hash_changes_with_every_field() -> None:
    """T-WLD-2: any single state change alters the hash."""
    canonical = canonical_state(add_everything_world())
    baseline = state_hash(add_everything_world())
    for path, value in _leaves(canonical):
        mutated = dict(canonical)
        node: Any = mutated
        for key in path[:-1]:
            node = node[int(key)] if isinstance(node, list) else node[key]
        last = path[-1]
        if isinstance(node, list):
            node[int(last)] = value + 1
        elif last == "slots":
            node[last] = [v + 1 for v in node[last]]
        else:
            node[last] = value + 1
        import hashlib
        import json

        payload = json.dumps(mutated, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        assert hashlib.sha256(payload.encode()).hexdigest() != baseline, f"field {path} ignored"


def test_snapshot_is_deep_and_roundtrips() -> None:
    """T-WLD-3: mutating the original after a snapshot never changes the snapshot."""
    world = add_everything_world()
    snap = snapshot_world(world)
    before = state_hash(world)
    world.belts[0].slots[0] = -1
    world.counters.arrivals += 5
    world.amrs[0].x = 5
    assert state_hash(snap) == before
    assert state_hash(snap) != state_hash(world)


def test_privileged_vector_shape() -> None:
    world = add_everything_world()
    vector = privileged_vector(world)
    assert len(vector) == VECTOR_LENGTH == vector_length(2, 2)
    assert vector[0] == 0
    infeed_count = BELT_COUNT_INDEX - 1 - INFEED_CAPACITY
    assert vector[infeed_count] == 1
    assert vector[BELT_COUNT_INDEX] == 2
    assert vector[amr_offset(vector)] == 2
    assert vector[amr_offset(vector) + 1 : amr_offset(vector) + 5] == [2, 7, -1, 0]
    base = len(vector) - 9
    assert vector[base : base + 5] == [0, 0, 0, 1000, 0]
    assert vector[base + 5] == 0
    assert vector[base + 6 : base + 9] == [0, world.van.timer, 0]


@pytest.mark.parametrize(
    ("label", "mutate"),
    [
        ("duplicate id", lambda w: w.infeed.append(w.infeed[0])),
        ("two containers", lambda w: (w.staging.append(w.infeed[0]), setattr(w, "infeed", []))),
        (
            "amr collision",
            lambda w: (setattr(w.amrs[1], "x", w.amrs[0].x), setattr(w.amrs[1], "y", w.amrs[0].y)),
        ),
        ("non-standable amr", lambda w: (setattr(w.amrs[0], "x", 1), setattr(w.amrs[0], "y", 5))),
        (
            "claw inconsistency",
            lambda w: (setattr(w.claw, "phase", 2), setattr(w.claw, "held_box", -1)),
        ),
        ("negative counter", lambda w: setattr(w.counters, "arrivals", -1)),
        ("broken conservation", lambda w: setattr(w.counters, "admitted", 7)),
        ("belt speed", lambda w: setattr(w.belts[0], "speed", 1001)),
        ("terminal box in container", lambda w: (setattr(w.boxes[0], "status", 5), None)),
    ],
)
def test_invariants_detect_planted_violations(label: str, mutate: Any) -> None:
    """T-WLD-4: each planted violation is reported."""
    world = add_everything_world()
    assert check_invariants(world) == []
    mutate(world)
    assert check_invariants(world), f"{label} not detected"


def test_box_and_staging_consistency() -> None:
    world = base_world()
    add_infeed_box(world, 2)
    assert check_invariants(world) == []
    add_belt_box(world, "belt_a", 2)
    assert check_invariants(world) == []
