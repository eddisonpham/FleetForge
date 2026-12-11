"""T-BLT-1..5: belt advance rules."""

from __future__ import annotations

from tests.helpers import add_belt_box, base_world

from fleetforge.dynamics.belts import advance_belts, update_belt
from fleetforge.world.state import Belt


def test_lone_box_advances_every_two_ticks() -> None:
    """T-BLT-1: at speed 1000 a box moves one slot every two ticks."""
    belt = Belt(slots=[4, -1, -1, -1, -1])
    assert update_belt(belt) is False
    assert belt.slots == [4, -1, -1, -1, -1]
    assert update_belt(belt) is True
    assert belt.slots == [-1, 4, -1, -1, -1]
    update_belt(belt)
    assert update_belt(belt) is True
    assert belt.slots == [-1, -1, 4, -1, -1]


def test_train_moves_together() -> None:
    """T-BLT-1: a contiguous train keeps its spacing."""
    belt = Belt(slots=[1, 2, 3, -1, -1])
    update_belt(belt)
    update_belt(belt)
    assert belt.slots == [-1, 1, 2, 3, -1]


def test_zero_speed_jams_without_burst() -> None:
    """T-BLT-2: a jam accumulates no progress and no burst follows."""
    belt = Belt(slots=[1, -1, -1, -1, -1], speed=0)
    for _ in range(10):
        assert update_belt(belt) is False
    assert belt.progress == 0
    assert belt.slots == [1, -1, -1, -1, -1]
    belt.speed = 1000
    update_belt(belt)
    assert belt.slots == [1, -1, -1, -1, -1]
    update_belt(belt)
    assert belt.slots == [-1, 1, -1, -1, -1]


def test_handoff_to_belt_b_only_when_free() -> None:
    """T-BLT-3: slot 4 of belt A leaves only into an empty belt B slot 0."""
    belt_a = Belt(slots=[-1, -1, -1, -1, 7])
    belt_b = Belt(slots=[-1, -1, -1, -1, -1])
    update_belt(belt_a, belt_b)
    update_belt(belt_a, belt_b)
    assert belt_a.slots[4] == -1
    assert belt_b.slots[0] == 7

    belt_a = Belt(slots=[-1, -1, -1, -1, 7])
    belt_b = Belt(slots=[9, -1, -1, -1, -1])
    update_belt(belt_a, belt_b)
    update_belt(belt_a, belt_b)
    assert belt_a.slots[4] == 7
    assert belt_b.slots[0] == 9


def test_belt_b_slot_four_stays() -> None:
    """T-BLT-4: a box in the claw pick slot waits."""
    belt_b = Belt(slots=[-1, -1, -1, -1, 3])
    for _ in range(6):
        update_belt(belt_b)
    assert belt_b.slots == [-1, -1, -1, -1, 3]


def test_half_speed_advances_every_four_ticks() -> None:
    """T-BLT-5: speed 500 advances one slot every four ticks."""
    belt = Belt(slots=[1, -1, -1, -1, -1], speed=500)
    for tick in range(1, 9):
        moved = update_belt(belt)
        assert moved == (tick % 4 == 0), f"tick {tick}"
    assert belt.slots == [-1, -1, 1, -1, -1]


def test_belt_b_updated_before_belt_a() -> None:
    """T-BLT-3: a slot freed by belt B can be used by belt A in the same tick."""
    world = base_world()
    box = add_belt_box(world, "belt_b", 0)
    add_belt_box(world, "belt_a", 4)
    world.belts[0].progress = 1000
    world.belts[1].progress = 1000
    advance_belts(world)
    assert world.belts[1].slots[1] == box
    assert world.belts[0].slots[4] == -1
    assert world.belts[1].slots[0] != -1


def test_third_line_handoff_uses_the_same_chain() -> None:
    """T-BLT-6: a three-line layout hands off through every line in one tick."""
    from tests.unit.test_layouts import many_lines

    from fleetforge.world.build import world_for_layout

    world = world_for_layout(many_lines())
    box = add_belt_box(world, 0, 2)
    for belt in world.belts:
        belt.progress = 1000
    advance_belts(world)
    assert world.belts[0].slots[2] == -1
    assert world.belts[1].slots[0] == box
