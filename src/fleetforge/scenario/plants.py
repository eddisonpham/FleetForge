"""Named plant layouts the example runs simulate (docs/04, D-024, D-028, D-035).

A plant chains one to five-cell conveyor line after another; each line starts next to the end of
the one before and the claw sits next to the end of the last. Any line may own a load cell next to
its entry, and every load cell keeps one supplier AMR busy, so a long chain gives a large crew
work instead of parking it. Fleets run from four to six AMRs on standable cells, and each plant
carries physical props (pallets, bins, chargers, barriers).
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
    props: tuple[tuple[str, Cell], ...] = (),
    extra_lines: tuple[tuple[Cell, ...], ...] = (),
    extra_loads: tuple[Cell, ...] = (),
    extra_picks: tuple[Cell, ...] = (),
    extra_drops: tuple[Cell, ...] = (),
) -> LayoutSpec:
    paths = (belt_a, belt_b, *extra_lines)
    belts = tuple(
        BeltSpec(
            id=f"belt_{index}",
            path=path,
            receives_from=None if index == 0 else f"belt_{index - 1}",
        )
        for index, path in enumerate(paths)
    )
    return LayoutSpec(
        id=layout_id,
        width=20,
        height=12,
        infeed_buffer=infeed_buffer,
        infeed_pick=infeed_pick,
        infeed_picks=extra_picks,
        belt_loads=(belt_load, *extra_loads),
        belts=belts,
        claw_base=claw_base,
        staging=staging,
        staging_pick=staging_pick,
        shelf_drop=shelf_drop,
        extra_shelf_drops=extra_drops,
        shelf=shelf,
        obstacles=obstacles,
        amr_starts=amr_starts,
        props=props,
    )


def _shelf(x: int, y0: int, y1: int) -> tuple[Cell, ...]:
    return tuple((x, y) for y in range(y0, y1 + 1))


PLANT_LAYOUTS: dict[str, LayoutSpec] = {
    # L: a straight run, a second line running right, and a short return line.
    "plant_l_shape": _layout(
        "plant_l_shape",
        infeed_buffer=(1, 1),
        infeed_pick=(2, 1),
        belt_load=(3, 1),
        belt_a=((4, 1), (5, 1), (6, 1), (7, 1), (7, 2)),
        belt_b=((7, 3), (7, 4), (8, 4), (9, 4), (10, 4)),
        claw_base=(12, 6),
        staging=(13, 6),
        staging_pick=(14, 6),
        shelf_drop=(15, 6),
        shelf=_shelf(18, 3, 5) + _shelf(19, 3, 5),
        amr_starts=((2, 8), (11, 8), (16, 8), (2, 10), (16, 10)),
        obstacles=((8, 2), (9, 2)),
        props=(
            ("pallet", (14, 7)),
            ("pallet", (15, 7)),
            ("bin", (16, 6)),
            ("barrier", (6, 9)),
            ("barrier", (7, 9)),
            ("charger", (2, 9)),
        ),
        extra_lines=(((11, 4), (11, 5), (10, 5), (10, 6), (11, 6)),),
        extra_loads=((8, 3), (11, 3)),
        extra_picks=((1, 2), (0, 1)),
    ),
    # Zigzag: up, right, down, then a second line climbing back.
    "plant_zigzag": _layout(
        "plant_zigzag",
        infeed_buffer=(1, 1),
        infeed_pick=(2, 1),
        belt_load=(3, 1),
        belt_a=((4, 1), (5, 1), (6, 1), (6, 2), (6, 3)),
        belt_b=((7, 3), (7, 2), (8, 2), (8, 3), (8, 4)),
        claw_base=(9, 4),
        staging=(10, 4),
        staging_pick=(11, 4),
        shelf_drop=(12, 4),
        shelf=_shelf(18, 3, 5) + _shelf(19, 3, 5),
        amr_starts=((2, 8), (12, 8), (16, 8), (2, 10), (16, 10)),
        obstacles=((11, 2), (12, 2)),
        props=(
            ("pallet", (14, 7)),
            ("pallet", (15, 7)),
            ("bin", (16, 6)),
            ("barrier", (10, 9)),
            ("barrier", (11, 9)),
            ("charger", (2, 9)),
        ),
    ),
    # Dual line: a long inbound run, then the outbound line doubles back.
    "plant_dual_line": _layout(
        "plant_dual_line",
        infeed_buffer=(1, 6),
        infeed_pick=(2, 6),
        belt_load=(3, 6),
        belt_a=((4, 6), (5, 6), (6, 6), (7, 6), (8, 6)),
        belt_b=((9, 6), (9, 5), (9, 4), (10, 4), (11, 4)),
        claw_base=(12, 4),
        staging=(12, 5),
        staging_pick=(13, 5),
        shelf_drop=(14, 5),
        shelf=_shelf(18, 3, 5) + _shelf(19, 3, 5),
        amr_starts=((2, 9), (13, 9), (16, 9), (2, 10), (16, 10), (5, 9)),
        obstacles=((4, 1), (5, 1)),
        props=(
            ("pallet", (14, 9)),
            ("pallet", (15, 9)),
            ("bin", (16, 8)),
            ("barrier", (11, 8)),
            ("barrier", (12, 8)),
            ("charger", (2, 8)),
        ),
    ),
    # Loop: a U that returns to a claw facing the infeed.
    "plant_loop": _layout(
        "plant_loop",
        infeed_buffer=(1, 2),
        infeed_pick=(2, 2),
        belt_load=(3, 2),
        belt_a=((4, 2), (5, 2), (6, 2), (7, 2), (8, 2)),
        belt_b=((9, 2), (10, 2), (10, 3), (11, 3), (11, 4)),
        claw_base=(12, 4),
        staging=(12, 3),
        staging_pick=(12, 2),
        shelf_drop=(13, 2),
        shelf=_shelf(18, 3, 5) + _shelf(19, 3, 5),
        amr_starts=((2, 8), (12, 8), (16, 8), (2, 10), (16, 10), (12, 10)),
        obstacles=((4, 5), (5, 5)),
        props=(
            ("pallet", (14, 7)),
            ("pallet", (15, 7)),
            ("bin", (16, 6)),
            ("barrier", (6, 9)),
            ("barrier", (7, 9)),
            ("charger", (2, 9)),
        ),
    ),
    # Compact: a tight S in the lower half, four robots.
    "plant_compact": _layout(
        "plant_compact",
        infeed_buffer=(1, 9),
        infeed_pick=(2, 9),
        belt_load=(3, 9),
        belt_a=((4, 9), (5, 9), (5, 8), (6, 8), (7, 8)),
        belt_b=((8, 8), (8, 9), (8, 10), (9, 10), (10, 10)),
        claw_base=(11, 10),
        staging=(12, 10),
        staging_pick=(13, 10),
        shelf_drop=(14, 10),
        shelf=_shelf(18, 8, 10) + _shelf(19, 8, 10),
        amr_starts=((2, 7), (16, 7), (2, 5), (16, 5)),
        obstacles=((4, 2), (5, 2)),
        props=(
            ("pallet", (15, 7)),
            ("bin", (15, 6)),
            ("charger", (9, 7)),
        ),
    ),
    # Wide: a broad S feeding a third line that doubles back, with a crew of six.
    "plant_wide": _layout(
        "plant_wide",
        infeed_buffer=(1, 3),
        infeed_pick=(2, 3),
        belt_load=(3, 3),
        belt_a=((4, 3), (5, 3), (6, 3), (6, 4), (6, 5)),
        belt_b=((7, 5), (8, 5), (8, 4), (9, 4), (10, 4)),
        claw_base=(14, 6),
        staging=(15, 6),
        staging_pick=(16, 6),
        shelf_drop=(17, 6),
        shelf=_shelf(18, 3, 5) + _shelf(19, 3, 5),
        amr_starts=((2, 8), (9, 8), (16, 8), (2, 10), (16, 10), (9, 10)),
        obstacles=((4, 1), (5, 1)),
        props=(
            ("pallet", (15, 7)),
            ("pallet", (15, 8)),
            ("barrier", (10, 9)),
            ("barrier", (11, 9)),
            ("charger", (2, 9)),
        ),
        extra_lines=(((11, 4), (12, 4), (12, 5), (12, 6), (13, 6)),),
        extra_loads=((7, 4), (11, 5)),
        extra_picks=((1, 2), (1, 4)),
    ),
    # Serpentine: a U on the inbound side feeding a second line running right.
    "plant_serpentine": _layout(
        "plant_serpentine",
        infeed_buffer=(1, 1),
        infeed_pick=(2, 1),
        belt_load=(3, 1),
        belt_a=((4, 1), (5, 1), (6, 1), (6, 2), (5, 2)),
        belt_b=((5, 3), (5, 4), (6, 4), (7, 4), (8, 4)),
        claw_base=(9, 4),
        staging=(10, 4),
        staging_pick=(11, 4),
        shelf_drop=(12, 4),
        shelf=_shelf(18, 3, 5) + _shelf(19, 3, 5),
        amr_starts=((2, 7), (10, 7), (16, 7), (2, 10), (16, 10), (10, 10)),
        obstacles=((10, 1), (11, 1)),
        props=(
            ("pallet", (13, 8)),
            ("pallet", (14, 8)),
            ("bin", (15, 8)),
            ("barrier", (7, 9)),
            ("barrier", (8, 9)),
            ("charger", (3, 9)),
        ),
    ),
    # Dock: a long low approach, a double turn, then a short return line.
    "plant_dock": _layout(
        "plant_dock",
        infeed_buffer=(1, 10),
        infeed_pick=(2, 10),
        belt_load=(3, 10),
        belt_a=((4, 10), (5, 10), (6, 10), (6, 9), (6, 8)),
        belt_b=((7, 8), (8, 8), (8, 9), (8, 10), (9, 10)),
        claw_base=(10, 10),
        staging=(11, 10),
        staging_pick=(12, 10),
        shelf_drop=(13, 10),
        shelf=_shelf(18, 8, 10) + _shelf(19, 8, 10),
        amr_starts=((2, 6), (10, 6), (16, 6), (2, 5), (16, 5)),
        obstacles=((4, 3), (5, 3)),
        props=(
            ("pallet", (14, 9)),
            ("pallet", (15, 9)),
            ("bin", (16, 8)),
            ("barrier", (4, 7)),
            ("barrier", (5, 7)),
            ("charger", (2, 4)),
        ),
    ),
    # Hub: three supply lanes meet one line that ends at a claw; two offload pads keep six
    # robots delivering at once.
    "plant_hub": _layout(
        "plant_hub",
        infeed_buffer=(1, 1),
        infeed_pick=(2, 1),
        belt_load=(3, 1),
        belt_a=((4, 1), (5, 1), (6, 1), (6, 2), (6, 3)),
        belt_b=((7, 3), (8, 3), (8, 4), (9, 4), (10, 4)),
        claw_base=(14, 6),
        staging=(15, 6),
        staging_pick=(16, 6),
        shelf_drop=(17, 6),
        shelf=_shelf(18, 3, 5) + _shelf(19, 3, 5),
        amr_starts=((2, 8), (9, 8), (16, 8), (2, 10), (9, 10), (16, 10)),
        obstacles=((12, 2), (13, 2)),
        props=(
            ("pallet", (15, 8)),
            ("bin", (13, 10)),
            ("charger", (2, 6)),
            ("barrier", (11, 6)),
        ),
        extra_lines=(((11, 4), (12, 4), (12, 5), (12, 6), (13, 6)),),
        extra_loads=((7, 4), (11, 5)),
        extra_picks=((1, 2), (0, 1)),
        extra_drops=((17, 8),),
    ),
    # Express: four short lines in a staircase, four supply lanes and two offload pads.
    "plant_express": _layout(
        "plant_express",
        infeed_buffer=(1, 3),
        infeed_pick=(2, 3),
        belt_load=(3, 3),
        belt_a=((4, 3), (5, 3), (6, 3), (6, 4), (6, 5)),
        belt_b=((7, 5), (8, 5), (8, 6), (8, 7), (8, 8)),
        claw_base=(15, 9),
        staging=(16, 9),
        staging_pick=(17, 9),
        shelf_drop=(18, 9),
        shelf=_shelf(18, 4, 6) + _shelf(19, 4, 6),
        amr_starts=((2, 7), (6, 7), (12, 7), (17, 7), (2, 10), (0, 11)),
        obstacles=((4, 1), (5, 1)),
        props=(
            ("pallet", (16, 7)),
            ("bin", (13, 6)),
            ("charger", (2, 5)),
        ),
        extra_lines=(
            ((9, 8), (10, 8), (10, 9), (11, 9), (12, 9)),
            ((13, 9), (14, 9)),
        ),
        extra_loads=((7, 4), (9, 7), (13, 8)),
        extra_picks=((1, 2), (0, 3), (1, 4)),
        extra_drops=((19, 9),),
    ),
    # Switchback: two tight turns, then a short return line to the claw.
    "plant_switchback": _layout(
        "plant_switchback",
        infeed_buffer=(8, 1),
        infeed_pick=(8, 2),
        belt_load=(8, 3),
        belt_a=((8, 4), (8, 5), (9, 5), (9, 4), (9, 3)),
        belt_b=((9, 2), (10, 2), (10, 3), (11, 3), (12, 3)),
        claw_base=(13, 3),
        staging=(13, 4),
        staging_pick=(14, 4),
        shelf_drop=(15, 4),
        shelf=_shelf(18, 2, 4) + _shelf(19, 2, 4),
        amr_starts=((8, 7), (14, 7), (2, 7), (18, 7)),
        obstacles=((4, 1), (5, 1)),
        props=(
            ("pallet", (15, 8)),
            ("pallet", (16, 8)),
            ("bin", (14, 8)),
            ("barrier", (10, 8)),
            ("barrier", (11, 8)),
            ("charger", (8, 9)),
        ),
    ),
}

__all__ = ["PLANT_LAYOUTS"]
