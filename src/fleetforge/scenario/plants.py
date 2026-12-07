"""Named plant layouts the example runs simulate (docs/04, D-024).

Every plant obeys the v1 layout rules: two conveyor lines of 1..5 cells, the second line starts
next to the end of the first, the load cell sits next to the first line's entry, and 2..4 AMRs
start on standable cells. The geometry differs: straight runs with corners, L and U shapes.
"""

from __future__ import annotations

from fleetforge.scenario.layouts import BeltSpec, LayoutSpec

Cell = tuple[int, int]


def _layout(
    layout_id: str,
    *,
    infeed_buffer: Cell,
    infeed_pick: Cell,
    belt_load: Cell,
    belt_a: tuple[Cell, ...],
    belt_b: tuple[Cell, ...],
    claw_base: Cell,
    staging: Cell,
    staging_pick: Cell,
    shelf_drop: Cell,
    shelf: tuple[Cell, ...],
    amr_starts: tuple[Cell, ...],
    obstacles: tuple[Cell, ...] = (),
) -> LayoutSpec:
    return LayoutSpec(
        id=layout_id,
        width=20,
        height=12,
        infeed_buffer=infeed_buffer,
        infeed_pick=infeed_pick,
        belt_load=belt_load,
        belts=(
            BeltSpec(id="belt_a", path=belt_a, receives_from=None),
            BeltSpec(id="belt_b", path=belt_b, receives_from="belt_a"),
        ),
        claw_base=claw_base,
        staging=staging,
        staging_pick=staging_pick,
        shelf_drop=shelf_drop,
        shelf=shelf,
        obstacles=obstacles,
        amr_starts=amr_starts,
    )


def _shelf(x: int, y0: int, y1: int) -> tuple[Cell, ...]:
    return tuple((x, y) for y in range(y0, y1 + 1))


PLANT_LAYOUTS: dict[str, LayoutSpec] = {
    # A conveyor that turns down, a second that turns right, three AMRs.
    "plant_l_shape": _layout(
        "plant_l_shape",
        infeed_buffer=(1, 2),
        infeed_pick=(2, 2),
        belt_load=(3, 2),
        belt_a=((4, 2), (5, 2), (6, 2), (6, 3), (6, 4)),
        belt_b=((6, 5), (7, 5), (8, 5)),
        claw_base=(9, 5),
        staging=(10, 5),
        staging_pick=(11, 5),
        shelf_drop=(12, 5),
        shelf=_shelf(18, 2, 4) + _shelf(19, 2, 4),
        obstacles=((8, 2), (9, 2)),
        amr_starts=((2, 7), (10, 7), (16, 7)),
    ),
    # Two zigzags with four AMRs on the floor.
    "plant_zigzag": _layout(
        "plant_zigzag",
        infeed_buffer=(1, 9),
        infeed_pick=(2, 9),
        belt_load=(3, 9),
        belt_a=((4, 9), (5, 9), (5, 8), (5, 7), (6, 7)),
        belt_b=((7, 7), (7, 6), (8, 6)),
        claw_base=(9, 6),
        staging=(10, 6),
        staging_pick=(11, 6),
        shelf_drop=(12, 6),
        shelf=_shelf(18, 2, 4) + _shelf(19, 2, 4),
        amr_starts=((2, 10), (10, 9), (16, 9), (17, 10)),
    ),
    # Upper line turns down into a lower line that runs back left.
    "plant_dual_line": _layout(
        "plant_dual_line",
        infeed_buffer=(1, 1),
        infeed_pick=(2, 1),
        belt_load=(3, 1),
        belt_a=((4, 1), (5, 1), (6, 1), (6, 2), (6, 3)),
        belt_b=((6, 4), (6, 5), (5, 5), (4, 5)),
        claw_base=(3, 5),
        staging=(4, 6),
        staging_pick=(5, 6),
        shelf_drop=(6, 6),
        shelf=_shelf(17, 8, 10) + _shelf(18, 8, 10),
        obstacles=((9, 2), (10, 2)),
        amr_starts=((2, 7), (10, 4), (16, 7)),
    ),
    # A U-shaped run with four AMRs.
    "plant_loop": _layout(
        "plant_loop",
        infeed_buffer=(2, 10),
        infeed_pick=(3, 10),
        belt_load=(4, 10),
        belt_a=((5, 10), (6, 10), (7, 10), (7, 9), (7, 8)),
        belt_b=((7, 7), (8, 7), (9, 7), (9, 8), (9, 9)),
        claw_base=(10, 9),
        staging=(11, 9),
        staging_pick=(12, 9),
        shelf_drop=(13, 9),
        shelf=_shelf(18, 2, 4) + _shelf(19, 2, 4),
        obstacles=((11, 3), (12, 3)),
        amr_starts=((3, 8), (12, 10), (16, 9), (17, 8)),
    ),
    # Tight corner near the claw, two AMRs.
    "plant_compact": _layout(
        "plant_compact",
        infeed_buffer=(8, 1),
        infeed_pick=(8, 2),
        belt_load=(8, 3),
        belt_a=((8, 4), (8, 5), (9, 5), (10, 5)),
        belt_b=((11, 5), (12, 5), (12, 6)),
        claw_base=(13, 6),
        staging=(13, 7),
        staging_pick=(14, 7),
        shelf_drop=(14, 8),
        shelf=_shelf(17, 2, 4) + _shelf(18, 2, 4),
        amr_starts=((9, 8), (16, 8)),
    ),
    # Long run that turns before the hand-off, then a second turn.
    "plant_wide": _layout(
        "plant_wide",
        infeed_buffer=(1, 5),
        infeed_pick=(2, 5),
        belt_load=(3, 5),
        belt_a=((4, 5), (5, 5), (6, 5), (7, 5), (7, 6)),
        belt_b=((8, 6), (9, 6), (10, 6), (10, 5), (10, 4)),
        claw_base=(11, 4),
        staging=(12, 4),
        staging_pick=(13, 4),
        shelf_drop=(14, 4),
        shelf=_shelf(18, 2, 4) + _shelf(19, 2, 4),
        obstacles=((4, 9), (5, 9)),
        amr_starts=((2, 8), (12, 8), (16, 8)),
    ),
}

__all__ = ["PLANT_LAYOUTS"]
