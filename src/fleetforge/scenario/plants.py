"""Named factory floors the example runs simulate (docs/04, decisions D-024, D-028, D-056).

The set is a ladder. ``plant_starter`` is one line and one claw; ``plant_l_shape`` adds a second
line; ``plant_hub`` adds a second package spawn point and a merge; ``plant_refinery`` puts a
refiner on each lane; ``plant_express`` has four lanes, two merges and two claw stations; and
``plant_mega`` adds a third spawn point. Every floor is a valid layout document and every example
run names one of them.
"""

from __future__ import annotations

from fleetforge.catalogue.materials import REFINER_TICKS
from fleetforge.scenario.layouts import BeltSpec, ClawSpec, LayoutSpec, ProcessorSpec

Cell = tuple[int, int]


def _plant(
    layout_id: str,
    *,
    lines: tuple[tuple[Cell, ...], ...],
    sources: tuple[tuple[str, ...], ...],
    loads: tuple[Cell, ...],
    spawns: tuple[tuple[Cell, Cell], ...],
    claw_bases: tuple[Cell, ...],
    claw_belts: tuple[int, ...],
    staging: Cell,
    staging_pick: Cell,
    shelf_drop: Cell,
    shelf: tuple[Cell, ...],
    amr_starts: tuple[Cell, ...],
    extra_staging_picks: tuple[Cell, ...] = (),
    extra_drops: tuple[Cell, ...] = (),
    processors: tuple[Cell, ...] = (),
    ticks: int = REFINER_TICKS,
    obstacles: tuple[Cell, ...] = (),
    props: tuple[tuple[str, Cell], ...] = (),
) -> LayoutSpec:
    """Build one floor from its lines, spawn points, claw stations and refiner cells."""
    belts = tuple(
        BeltSpec(
            id=f"belt_{index}",
            path=path,
            receives_from=sources[index][0] if sources[index] else None,
            merge_from=tuple(sources[index][1:]),
        )
        for index, path in enumerate(lines)
    )
    refiner_specs = tuple(
        ProcessorSpec(
            id=f"refiner_{index}",
            cell=cell,
            belt_index=next(belt_index for belt_index, path in enumerate(lines) if cell in path),
            ticks=ticks,
        )
        for index, cell in enumerate(processors)
    )
    extra_claws = tuple(
        ClawSpec(f"claw_{index + 1}", base, claw_belts[index + 1])
        for index, base in enumerate(claw_bases[1:])
    )
    return LayoutSpec(
        id=layout_id,
        width=20,
        height=12,
        infeed_buffer=spawns[0][0],
        infeed_pick=spawns[0][1],
        infeed_picks=tuple(pick for _, pick in spawns[1:]),
        extra_infeeds=tuple(buffer for buffer, _ in spawns[1:]),
        belt_loads=loads,
        belts=belts,
        claw_base=claw_bases[0],
        claw_belt=claw_belts[0],
        staging=staging,
        staging_pick=staging_pick,
        staging_picks=extra_staging_picks,
        shelf_drop=shelf_drop,
        extra_shelf_drops=extra_drops,
        shelf=shelf,
        obstacles=obstacles,
        amr_starts=amr_starts,
        props=props,
        extra_claws=extra_claws,
        processors=refiner_specs,
    )


def _shelf(x0: int, y0: int, y1: int, width: int = 2) -> tuple[Cell, ...]:
    return tuple((x, y) for x in range(x0, x0 + width) for y in range(y0, y1 + 1))


PLANT_LAYOUTS: dict[str, LayoutSpec] = {
    # ---------------- 1. Starter: one lane, one claw -----------------------
    "plant_starter": _plant(
        "plant_starter",
        lines=(((4, 5), (5, 5), (6, 5), (6, 6), (6, 7)),),
        sources=((),),
        loads=((3, 5),),
        spawns=(((1, 5), (2, 5)),),
        claw_bases=((7, 7),),
        claw_belts=(0,),
        staging=(8, 7),
        staging_pick=(8, 8),
        shelf_drop=(9, 8),
        shelf=_shelf(18, 4, 6),
        amr_starts=((2, 9), (10, 9)),
        obstacles=((4, 1), (5, 1)),
        props=(("pallet", (14, 8)), ("bin", (15, 8)), ("charger", (2, 3))),
    ),
    # ---------------- 2. L: two lanes, one claw ----------------------------
    "plant_l_shape": _plant(
        "plant_l_shape",
        lines=(
            ((4, 2), (5, 2), (6, 2), (6, 3), (6, 4)),
            ((7, 4), (8, 4), (9, 4), (9, 5), (9, 6)),
        ),
        sources=((), ("belt_0",)),
        loads=((3, 2),),
        spawns=(((1, 2), (2, 2)),),
        claw_bases=((10, 6),),
        claw_belts=(1,),
        staging=(11, 6),
        staging_pick=(11, 7),
        shelf_drop=(12, 7),
        shelf=_shelf(18, 3, 5),
        amr_starts=((2, 8), (16, 8), (2, 10), (16, 10)),
        obstacles=((4, 1), (5, 1)),
        props=(
            ("pallet", (14, 8)),
            ("bin", (15, 8)),
            ("barrier", (8, 9)),
            ("charger", (2, 4)),
        ),
    ),
    # ---------------- 3. Hub: two spawns merge -----------------------------
    "plant_hub": _plant(
        "plant_hub",
        lines=(
            ((3, 4), (4, 4), (5, 4), (6, 4), (7, 4)),
            ((8, 1), (8, 2), (8, 3)),
            ((8, 4), (9, 4), (10, 4), (10, 5), (10, 6)),
        ),
        sources=((), (), ("belt_0", "belt_1")),
        loads=((2, 4), (9, 1)),
        spawns=(((0, 4), (1, 4)), ((10, 2), (9, 2))),
        claw_bases=((11, 6),),
        claw_belts=(2,),
        staging=(12, 6),
        staging_pick=(12, 7),
        shelf_drop=(13, 7),
        shelf=_shelf(18, 3, 6),
        amr_starts=((2, 7), (5, 10), (14, 8), (16, 10)),
        extra_staging_picks=((12, 5),),
        extra_drops=((13, 5),),
        processors=((8, 2),),
        obstacles=((4, 0), (5, 0)),
        props=(
            ("pallet", (14, 9)),
            ("bin", (15, 9)),
            ("barrier", (6, 10)),
            ("charger", (2, 2)),
        ),
    ),
    # ---------------- 4. Refinery: a refiner on each lane ------------------
    "plant_refinery": _plant(
        "plant_refinery",
        lines=(
            ((3, 4), (4, 4), (5, 4), (6, 4), (7, 4)),
            ((8, 1), (8, 2), (8, 3)),
            ((8, 4), (9, 4), (10, 4), (10, 5), (10, 6)),
        ),
        sources=((), (), ("belt_0", "belt_1")),
        loads=((2, 4), (9, 1)),
        spawns=(((0, 4), (1, 4)), ((10, 2), (9, 2))),
        claw_bases=((11, 6),),
        claw_belts=(2,),
        staging=(12, 6),
        staging_pick=(12, 7),
        shelf_drop=(13, 7),
        shelf=_shelf(18, 3, 6),
        amr_starts=((2, 7), (5, 10), (14, 8), (16, 10)),
        extra_staging_picks=((12, 5),),
        extra_drops=((13, 5),),
        processors=((5, 4), (8, 2)),
        ticks=5,
        obstacles=((4, 0), (5, 0)),
        props=(
            ("pallet", (14, 9)),
            ("bin", (15, 9)),
            ("barrier", (6, 10)),
            ("charger", (2, 2)),
        ),
    ),
    # ---------------- 5. Express: two merges, two claws --------------------
    "plant_express": _plant(
        "plant_express",
        lines=(
            ((4, 3), (5, 3), (6, 3), (7, 3), (8, 3)),
            ((9, 1), (9, 2), (9, 3), (9, 4)),
            ((4, 9), (5, 9), (6, 9), (7, 9), (8, 9)),
            ((9, 11), (9, 10), (9, 9), (9, 8)),
            ((8, 4), (8, 5), (9, 5), (10, 5)),
            ((8, 8), (8, 7), (9, 7), (10, 7)),
        ),
        sources=(
            (),
            (),
            (),
            (),
            ("belt_0", "belt_1"),
            ("belt_2", "belt_3"),
        ),
        loads=((3, 3), (10, 1), (3, 9), (10, 11)),
        spawns=(((1, 3), (2, 3)), ((1, 9), (2, 9))),
        claw_bases=((11, 5), (11, 7)),
        claw_belts=(4, 5),
        staging=(12, 6),
        staging_pick=(12, 5),
        shelf_drop=(13, 5),
        shelf=_shelf(18, 4, 7),
        amr_starts=((2, 6), (6, 6), (16, 6), (2, 11), (6, 11), (16, 11)),
        extra_staging_picks=((12, 7),),
        extra_drops=((13, 7), (13, 6)),
        processors=((9, 3), (9, 9)),
        ticks=6,
        obstacles=((4, 0), (5, 0)),
        props=(
            ("pallet", (14, 9)),
            ("pallet", (15, 9)),
            ("bin", (16, 9)),
            ("barrier", (3, 7)),
            ("barrier", (4, 7)),
            ("charger", (0, 1)),
        ),
    ),
    # ---------------- 6. Mega: three spawns, two claws ---------------------
    "plant_mega": _plant(
        "plant_mega",
        lines=(
            ((4, 3), (5, 3), (6, 3), (7, 3), (8, 3)),
            ((9, 1), (9, 2), (9, 3), (9, 4)),
            ((4, 9), (5, 9), (6, 9), (7, 9), (8, 9)),
            ((9, 11), (9, 10), (9, 9), (9, 8)),
            ((8, 4), (8, 5), (9, 5), (10, 5)),
            ((8, 8), (8, 7), (9, 7), (10, 7)),
        ),
        sources=(
            (),
            (),
            (),
            (),
            ("belt_0", "belt_1"),
            ("belt_2", "belt_3"),
        ),
        loads=((3, 3), (10, 1), (3, 9), (10, 11)),
        spawns=(((1, 3), (2, 3)), ((1, 9), (2, 9)), ((0, 0), (1, 0))),
        claw_bases=((11, 5), (11, 7)),
        claw_belts=(4, 5),
        staging=(12, 6),
        staging_pick=(12, 5),
        shelf_drop=(13, 5),
        shelf=_shelf(18, 4, 7),
        amr_starts=((2, 6), (6, 6), (16, 6), (2, 11), (6, 11), (16, 11)),
        extra_staging_picks=((12, 7),),
        extra_drops=((13, 7), (13, 6)),
        processors=((9, 3), (9, 9)),
        ticks=6,
        obstacles=((4, 0), (5, 0)),
        props=(
            ("pallet", (14, 9)),
            ("pallet", (15, 9)),
            ("bin", (16, 9)),
            ("barrier", (3, 7)),
            ("barrier", (4, 7)),
            ("charger", (17, 3)),
        ),
    ),
}

__all__ = ["PLANT_LAYOUTS"]
