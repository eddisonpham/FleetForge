"""T-EX-1..3: the example runs and their measured profit (docs/10)."""

from __future__ import annotations

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.registry import FACTORIES
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.presets import preset_paths
from fleetforge.server.examples import EXAMPLE_RUNS, ExampleRun, example_rows, measure

THEMES = {"sunny", "sky", "mint", "coral", "grape", "lemon"}


def test_the_examples_are_unique_and_valid() -> None:
    """T-EX-1: ids, plants and seeds are valid; a layout may host two runs."""
    assert len(EXAMPLE_RUNS) == 9
    assert len({entry.id for entry in EXAMPLE_RUNS}) == 9
    assert {entry.layout for entry in EXAMPLE_RUNS} >= {"plant_hub", "plant_express", "plant_mega"}
    assert {entry.theme for entry in EXAMPLE_RUNS} == THEMES
    presets = set(preset_paths())
    for entry in EXAMPLE_RUNS:
        assert entry.scenario in presets, entry.scenario
        assert 0 <= entry.seed <= 999
        assert entry.speed in (1, 2, 5, 10, 30)
        assert layout_for(entry.layout).amr_starts
        assert {"amr_0", "amr_1", "claw_0"} <= set(entry.controllers)
        assert set(entry.controllers) == set(
            agent_names(
                len(layout_for(entry.layout).amr_starts),
                len(layout_for(entry.layout).claw_specs()),
            )
        )
        assert set(entry.controllers.values()) <= set(FACTORIES)


def test_an_example_measures_its_profit_with_the_simulation() -> None:
    """T-EX-2: the shown profit comes from a real run, not a constant."""
    entry = ExampleRun(
        "probe",
        "Probe",
        "A short nominal shift.",
        "Test",
        "nominal",
        7,
        "plant_l_shape",
        "sunny",
        5,
        {"amr_0": "dispatch", "amr_1": "dispatch", "claw_0": "fixed_roles"},
    )
    measured = measure(entry)
    assert measured["profit"] == measured["revenue"] - measured["cost_total"]
    assert measured["revenue"] > 0
    assert measured["shipped"] > 0


def test_example_rows_carry_the_product_mix_and_profit() -> None:
    """T-EX-3: every row the viewer reads carries the measured profit and shipments."""
    rows = example_rows()
    assert len(rows) == 9
    assert {row["id"] for row in rows} == {entry.id for entry in EXAMPLE_RUNS}
    for row in rows:
        assert isinstance(row["profit"], int)
        assert isinstance(row["revenue"], int)
        assert row["profit"] == row["revenue"] - row["cost_total"]
        assert row["shipped"] >= 0
