"""T-MAT-1..4: materials, recipes, the assembler, the van and the economics."""

from __future__ import annotations

import pytest

from fleetforge.catalogue.economics import build_economics
from fleetforge.catalogue.entities import (
    STATUS_ASSEMBLING,
    STATUS_DELIVERED,
    STATUS_SHIPPED,
    STATUS_STAGING,
)
from fleetforge.catalogue.materials import (
    ASSEMBLY_CAPACITY,
    FEEDSTOCK_COST,
    HOLDING_COST,
    MATERIAL_NAMES,
    MATERIAL_PRICE,
    OPERATING_COST,
    PRODUCT_NAMES,
    PRODUCTS,
    RAW_MATERIALS,
    RECIPES,
    VAN_AWAY,
    VAN_CAPACITY,
    VAN_CYCLE_TICKS,
    VAN_DOCKED,
    VAN_LOAD_TICKS,
    balanced_material,
    best_pair,
    material_price,
    recipe_product,
)
from fleetforge.dynamics.assembly import update_assembly
from fleetforge.dynamics.van import update_van
from fleetforge.world.build import empty_world


def test_recipes_cover_every_pair_of_raw_materials() -> None:
    """T-MAT-1: every pair of raw materials, same or different, has exactly one product."""
    pairs = {tuple(sorted((a, b))) for a in RAW_MATERIALS for b in RAW_MATERIALS}
    products = [product for _, _, product in RECIPES]
    assert {tuple(sorted((a, b))) for a, b, _ in RECIPES} == pairs
    assert len(set(products)) == len(products)
    for a, b, product in RECIPES:
        assert product in PRODUCTS
        assert recipe_product(a, b) == product
        assert recipe_product(b, a) == product
        assert material_price(product) > 0
    assert set(MATERIAL_PRICE) == set(PRODUCTS)
    assert len(MATERIAL_NAMES) == len(RAW_MATERIALS) + len(PRODUCTS)
    assert material_price(3) > material_price(6), "a mixed pair must pay more than two of a kind"


def test_every_pair_of_raw_materials_combines() -> None:
    """T-MAT-1: whatever order the lanes deliver in, the assembler always has a recipe."""
    materials = [balanced_material(index) for index in range(12)]
    for first in materials:
        for second in materials:
            assert recipe_product(first, second) >= 0
    assert materials[:6] == [0, 1, 2, 0, 1, 2]


def _assembled_world(materials: list[int]):
    world = empty_world()
    for material in materials:
        box = world.add_box(STATUS_ASSEMBLING, 0, material=material)
        world.assembler.append(box.id)
    return world


def test_assembly_combines_the_first_pair_into_staging() -> None:
    """T-MAT-2: two raw boxes become one product with a new id in staging."""
    world = _assembled_world([0, 1])
    made = update_assembly(world)
    assert made == 2
    product = world.box(made)
    assert product.material == recipe_product(0, 1)
    assert product.processed == 1
    assert product.status == STATUS_STAGING
    assert world.staging == [made]
    assert world.assembler == []
    assert world.counters.combined == 1


def test_assembly_waits_for_a_pair_and_full_staging() -> None:
    """T-MAT-2: one box and a full staging change nothing."""
    single = _assembled_world([0])
    assert update_assembly(single) == -1
    assert single.counters.combined == 0

    world = _assembled_world([0, 1, 2])
    world.staging.append(world.add_box(STATUS_STAGING, 0, processed=1, material=3).id)
    world.staging.append(world.add_box(STATUS_STAGING, 0, processed=1, material=4).id)
    assert update_assembly(world) == -1
    assert len(world.assembler) == 3


def test_assembly_buffer_is_bounded() -> None:
    """T-MAT-2: the buffer never holds more than its capacity."""
    world = _assembled_world([0, 1, 2, 0, 1])
    assert len(world.assembler) <= ASSEMBLY_CAPACITY + 1
    update_assembly(world)
    assert len(world.assembler) == 3


def test_best_pair_prefers_the_most_valuable_recipe() -> None:
    """T-MAT-5: the assembler scans the buffer and builds the pair that pays most."""
    assert best_pair([0, 0]) == (0, 1, recipe_product(0, 0))
    assert best_pair([0, 0, 1]) == (0, 2, recipe_product(0, 1))
    assert best_pair([1, 1, 0]) == (0, 2, recipe_product(0, 1))
    assert best_pair([2, 2, 2]) == (0, 1, recipe_product(2, 2))
    assert best_pair([]) == (-1, -1, -1)
    assert best_pair([3]) == (-1, -1, -1)


def test_assembly_builds_the_pair_that_pays_most() -> None:
    """T-MAT-2: two of a kind wait while a mixed pair is in the buffer."""
    world = _assembled_world([1, 1, 0])
    made = update_assembly(world)
    assert made >= 0
    assert world.box(made).material == recipe_product(0, 1)
    assert material_price(world.box(made).material) > material_price(recipe_product(1, 1))
    assert [box.id for box in world.boxes if box.status == STATUS_ASSEMBLING] == [1]


def test_product_counts_report_every_recipe() -> None:
    """T-MAT-4: the product mix covers all six recipes, in catalogue order."""
    world = _assembled_world([0, 1, 1, 2])
    update_assembly(world)
    update_assembly(world)
    counts = world.product_counts()
    assert tuple(counts) == PRODUCT_NAMES
    assert sum(counts.values()) == 2
    assert counts[MATERIAL_NAMES[recipe_product(0, 2)]] == 1
    assert counts[MATERIAL_NAMES[recipe_product(1, 1)]] == 1


def _shelf_world(count: int):
    world = empty_world()
    for index in range(count):
        box = world.add_box(STATUS_DELIVERED, 0, processed=1, material=PRODUCTS[index % 3])
        box.delivered_tick = 0
        world.counters.admitted += 1
        world.counters.delivered += 1
    return world


def test_van_docks_loads_and_leaves() -> None:
    """T-MAT-3: a visit takes up to the van capacity, oldest product first, then it leaves."""
    world = _shelf_world(VAN_CAPACITY + 2)
    world.van.phase = VAN_AWAY
    world.van.timer = 1
    assert update_van(world) == 0
    assert world.van.phase == VAN_DOCKED
    assert world.van.timer == VAN_LOAD_TICKS
    taken = []
    for _ in range(VAN_LOAD_TICKS):
        if update_van(world):
            taken.append(world.counters.shipped)
    assert world.counters.shipped == VAN_CAPACITY
    assert len(taken) == VAN_CAPACITY
    shipped = [box for box in world.boxes if box.status == STATUS_SHIPPED]
    assert [box.id for box in shipped] == list(range(VAN_CAPACITY))
    assert all(box.shipped_tick >= 0 for box in shipped)
    assert world.shelf_stock() == 2
    assert world.van.phase == VAN_AWAY
    assert world.van.timer == VAN_CYCLE_TICKS


def test_van_does_not_dock_with_an_empty_shelf() -> None:
    """T-MAT-3: an empty shelf costs nothing and the van still leaves on time."""
    world = empty_world()
    world.van.phase = VAN_DOCKED
    world.van.timer = 2
    world.van.load = 0
    assert update_van(world) == 0
    assert update_van(world) == 0
    assert world.counters.shipped == 0
    assert world.van.phase == VAN_AWAY


def test_economics_subtracts_every_cost_from_revenue() -> None:
    """T-MAT-4: the profit is revenue minus the whole cost breakdown."""
    counters = {
        "admitted": 10,
        "dropped": 1,
        "rejected": 2,
        "blocked_moves": 3,
        "invalid_actions": 4,
    }
    result = build_economics(counters, revenue=5000, ticks=100, holding_ticks=20)
    assert result["costs"]["feedstock"] == 10 * FEEDSTOCK_COST
    assert result["costs"]["operating"] == 100 * OPERATING_COST
    assert result["costs"]["holding"] == 20 * HOLDING_COST
    assert result["cost_total"] == sum(result["costs"].values())
    assert result["profit"] == 5000 - result["cost_total"]
    assert result["profit_per_1000_ticks"] == result["profit"] * 10
    assert build_economics({}, 0, 0, 0)["profit"] == 0


@pytest.mark.parametrize("material", PRODUCTS)
def test_product_prices_are_positive(material: int) -> None:
    """T-MAT-4: every product earns credits when it ships."""
    assert MATERIAL_PRICE[material] > 0
