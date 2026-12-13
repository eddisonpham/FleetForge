"""Materials, recipes, van schedule and economics constants (docs/04 section 9)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

# --- Materials (docs/04 section 9.1) ---------------------------------------
MATERIAL_NAMES: Final = (
    "wood",
    "metal",
    "plastic",
    "crate",
    "panel",
    "bin",
    "plank",
    "ingot",
    "shell",
)
RAW_MATERIALS: Final = (0, 1, 2)
PRODUCTS: Final = (3, 4, 5, 6, 7, 8)
PRODUCT_NAMES: Final = tuple(MATERIAL_NAMES[material] for material in PRODUCTS)
MATERIAL_COUNT: Final = len(MATERIAL_NAMES)

# (input a, input b, product). Mixed pairs pay best; two of a kind still sell for less, which
# keeps the assembler live whatever order the lanes deliver in.
RECIPES: Final = (
    (0, 1, 3),
    (1, 2, 4),
    (0, 2, 5),
    (0, 0, 6),
    (1, 1, 7),
    (2, 2, 8),
)

# --- Assembly (docs/04 section 9.2) ----------------------------------------
ASSEMBLY_CAPACITY: Final = 4

# --- Refining machines (docs/04 section 9.6) -------------------------------
# A refiner turns one raw material into one finished product. It is the cheap, fast route: a
# refined box skips the assembler, sells for less than a mixed pair, and adds a machine that can
# break down and stall its lane.
REFINE_PRODUCT: Final = {0: 6, 1: 7, 2: 8}
REFINER_TICKS: Final = 8

# --- Delivery van (docs/04 section 9.4) ------------------------------------
VAN_AWAY: Final = 0
VAN_DOCKED: Final = 1
VAN_CYCLE_TICKS: Final = 60
VAN_LOAD_TICKS: Final = 8
VAN_CAPACITY: Final = 6
VAN_FIRST_DOCK: Final = 50

# --- Economics (docs/04 section 9.5) --------------------------------------
MATERIAL_PRICE: Final = {3: 900, 4: 1000, 5: 1100, 6: 400, 7: 450, 8: 500}
FEEDSTOCK_COST: Final = 60
OPERATING_COST: Final = 1
HOLDING_COST: Final = 2
DROP_PENALTY: Final = 250
REJECT_PENALTY: Final = 40
BLOCKED_MOVE_PENALTY: Final = 1
INVALID_ACTION_PENALTY: Final = 5


def recipe_product(first: int, second: int) -> int:
    """Product made from two raw materials, or -1 when they are not raw materials."""
    low, high = min(first, second), max(first, second)
    for a, b, product in RECIPES:
        if (a, b) == (low, high):
            return product
    return -1


def best_pair(materials: Sequence[int]) -> tuple[int, int, int]:
    """Indices and product of the most valuable pair in a buffer (docs/04 section 9.2).

    The assembler builds the product that sells for most, not just the two oldest boxes. A tie
    keeps the earliest pair, so the choice is a pure function of the buffer contents.
    """
    best: tuple[int, int, int] = (-1, -1, -1)
    best_price = 0
    for first in range(len(materials)):
        for second in range(first + 1, len(materials)):
            product = recipe_product(materials[first], materials[second])
            if product < 0:
                continue
            price = material_price(product)
            if price > best_price:
                best = (first, second, product)
                best_price = price
    return best


def balanced_material(box_id: int) -> int:
    """Raw material of an admitted box: ids cycle through the raw materials.

    A run of arrivals spreads over all three materials, and the viewer can colour any raw box
    from its id in live and replay frames alike.
    """
    return box_id % len(RAW_MATERIALS)


def refined_product(material: int) -> int:
    """Product a refiner makes from a raw material, or -1 for anything else."""
    return int(REFINE_PRODUCT.get(material, -1))


def material_price(material: int) -> int:
    """Credits paid for one shipped product; 0 for anything that is not a product."""
    return int(MATERIAL_PRICE.get(material, 0))


__all__ = [
    "ASSEMBLY_CAPACITY",
    "BLOCKED_MOVE_PENALTY",
    "DROP_PENALTY",
    "FEEDSTOCK_COST",
    "HOLDING_COST",
    "INVALID_ACTION_PENALTY",
    "MATERIAL_COUNT",
    "MATERIAL_NAMES",
    "PRODUCT_NAMES",
    "MATERIAL_PRICE",
    "OPERATING_COST",
    "PRODUCTS",
    "RAW_MATERIALS",
    "RECIPES",
    "REFINER_TICKS",
    "REFINE_PRODUCT",
    "refined_product",
    "REJECT_PENALTY",
    "VAN_AWAY",
    "VAN_CAPACITY",
    "VAN_CYCLE_TICKS",
    "VAN_DOCKED",
    "VAN_FIRST_DOCK",
    "VAN_LOAD_TICKS",
    "balanced_material",
    "best_pair",
    "material_price",
    "recipe_product",
]
