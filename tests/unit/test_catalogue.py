"""T-CAT-1: the catalogue matches docs/04 and docs/06 exactly."""

from __future__ import annotations

from fleetforge.catalogue import entities as cat


def test_event_types_and_indices() -> None:
    assert cat.EVENT_TYPE_NAMES == (
        "belt_slowdown",
        "belt_jam",
        "claw_grasp_failure",
        "claw_payload_drop",
        "amr_unavailable",
        "demand_surge",
        "sensor_dropout",
        "machine_breakdown",
    )
    assert cat.EVENT_TYPE_INDEX["belt_jam"] == 1
    assert cat.EVENT_ELIGIBLE_TARGETS[2] == (2,)
    assert cat.EVENT_ELIGIBLE_TARGETS[4] == (3, 4)
    assert cat.EVENT_ELIGIBLE_TARGETS[7] == (0, 1)


def test_targets_and_stages() -> None:
    assert cat.TARGET_NAMES == (
        "belt_a",
        "belt_b",
        "claw",
        "amr_0",
        "amr_1",
        "demand",
        "sensor",
    )
    assert cat.STAGE_ROOT_BY_TARGET[0] == (1,)
    assert cat.STAGE_ROOT_BY_TARGET[3] == (0, 3)
    assert cat.STAGE_ROOT_BY_TARGET[6] == ()


def test_layout_cells() -> None:
    assert cat.INFEED_BUFFER == (1, 5)
    assert cat.INFEED_PICK == (2, 5)
    assert cat.BELT_LOAD == (3, 5)
    assert cat.BELT_A_CELLS == ((4, 5), (5, 5), (6, 5), (7, 5), (8, 5))
    assert cat.BELT_B_CELLS == ((9, 5), (10, 5), (11, 5), (12, 5), (13, 5))
    assert cat.CLAW_BASE == (14, 5)
    assert cat.STAGING_CELL == (15, 5)
    assert cat.STAGING_PICK == (16, 5)
    assert cat.SHELF_DROP == (17, 5)
    assert (18, 3) in cat.SHELF_CELLS and (19, 8) in cat.SHELF_CELLS
    assert cat.OBSTACLES == ((7, 8), (8, 8), (11, 2), (12, 2))


def test_standability() -> None:
    assert cat.standable(2, 5)
    assert cat.standable(3, 5)
    assert cat.standable(0, 0)
    assert not cat.standable(1, 5)
    assert not cat.standable(4, 5)
    assert not cat.standable(14, 5)
    assert not cat.standable(18, 3)
    assert not cat.standable(7, 8)
    assert not cat.standable(-1, 0)
    assert not cat.standable(20, 0)
    assert not cat.standable(0, 12)


def test_constants() -> None:
    assert cat.GRID_WIDTH == 20 and cat.GRID_HEIGHT == 12
    assert cat.BELT_SLOTS == 5
    assert cat.BELT_PERIOD_PERMILLE == 2000
    assert cat.INFEED_CAPACITY == 6
    assert cat.STAGING_CAPACITY == 2
    assert cat.CLAW_ACQUIRE_TICKS == 2
    assert cat.CLAW_TRANSFER_TICKS == 3
    assert cat.AMR_START == ((2, 7), (16, 7))


def test_counter_names() -> None:
    assert len(cat.COUNTER_NAMES) == 13
    assert cat.COUNTER_NAMES[0] == "arrivals"
    assert cat.COUNTER_NAMES[-2] == "combined"
    assert cat.COUNTER_NAMES[-1] == "shipped"
