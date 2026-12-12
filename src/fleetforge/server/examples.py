"""The nine example runs of the viewer, with their measured net profit (docs/10, B-013).

One definition site for the examples: the viewer reads this list from ``GET /api/examples``. The
profit of a run is measured once per process by replaying its scenario, layout, seed and
controllers headless for the preset horizon, then cached.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final


@dataclass(frozen=True, slots=True)
class ExampleRun:
    """One example run: its scenario, plant, seed, controllers and theme."""

    id: str
    title: str
    blurb: str
    badge: str
    scenario: str
    seed: int
    layout: str
    theme: str
    speed: int
    controllers: dict[str, str]

    def as_row(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "blurb": self.blurb,
            "badge": self.badge,
            "scenario": self.scenario,
            "seed": self.seed,
            "layout": self.layout,
            "theme": self.theme,
            "speed": self.speed,
            "controllers": dict(self.controllers),
        }


EXAMPLE_RUNS: Final = (
    ExampleRun(
        "first-shift",
        "Nominal baseline",
        "Calm line with no generated disruptions. Good first run.",
        "Baseline",
        "nominal",
        7,
        "plant_l_shape",
        "sunny",
        5,
        {"amr_0": "dispatch", "amr_1": "dispatch", "claw_0": "fixed_roles"},
    ),
    ExampleRun(
        "belt-blues",
        "Conveyor faults",
        "Belt slowdowns and jams on either conveyor segment.",
        "Single fault",
        "single_conveyor",
        11,
        "plant_wide",
        "sky",
        5,
        {"amr_0": "dispatch", "amr_1": "dispatch", "claw_0": "fixed_roles"},
    ),
    ExampleRun(
        "claw-drill",
        "Claw faults",
        "Grasp failures and payload drops at the claw station.",
        "Single fault",
        "single_claw",
        3,
        "plant_zigzag",
        "mint",
        10,
        {"amr_0": "dispatch", "amr_1": "dispatch", "claw_0": "recovery_aware"},
    ),
    ExampleRun(
        "robot-downtime",
        "AMR outage and demand",
        "One robot offline while a demand surge builds the queue.",
        "Compound",
        "compound_amr_demand",
        21,
        "plant_dual_line",
        "coral",
        10,
        {"amr_0": "dispatch", "amr_1": "dispatch", "claw_0": "greedy_nearest"},
    ),
    ExampleRun(
        "peak-week",
        "Severe shift",
        "Demand surges, sensor dropouts and belt faults together.",
        "Stress",
        "shifted_severe",
        5,
        "plant_loop",
        "grape",
        10,
        {"amr_0": "dispatch", "amr_1": "dispatch", "claw_0": "recovery_aware"},
    ),
    ExampleRun(
        "night-crew",
        "Night crew",
        "Four robots on a serpentine line with a late demand spike.",
        "Fleet",
        "single_demand",
        17,
        "plant_serpentine",
        "grape",
        10,
        {
            "amr_0": "dispatch",
            "amr_1": "dispatch",
            "amr_2": "dispatch",
            "amr_3": "dispatch",
            "claw_0": "fixed_roles",
        },
    ),
    ExampleRun(
        "dock-rush",
        "Dock rush",
        "Long inbound run, two corners and a sensor dropout.",
        "Layout",
        "single_sensor",
        29,
        "plant_dock",
        "sky",
        10,
        {"amr_0": "dispatch", "amr_1": "dispatch", "claw_0": "fixed_roles"},
    ),
    ExampleRun(
        "corner-jam",
        "Corner jam",
        "Tight switchback with a belt jam right after the turn.",
        "Layout",
        "single_conveyor",
        33,
        "plant_switchback",
        "coral",
        5,
        {"amr_0": "dispatch", "amr_1": "dispatch", "claw_0": "recovery_aware"},
    ),
    ExampleRun(
        "hub-rush",
        "Hub rush",
        "Three supply lanes meet one claw, with two offload pads for six robots.",
        "Layout",
        "single_demand",
        19,
        "plant_hub",
        "mint",
        10,
        {
            "amr_0": "dispatch",
            "amr_1": "dispatch",
            "amr_2": "dispatch",
            "amr_3": "greedy_nearest",
            "amr_4": "dispatch",
            "amr_5": "dispatch",
            "claw_0": "fixed_roles",
        },
    ),
    ExampleRun(
        "express-line",
        "Express line",
        "Four short lines in a staircase: a long run for every robot.",
        "Layout",
        "nominal",
        23,
        "plant_express",
        "sky",
        10,
        {
            "amr_0": "dispatch",
            "amr_1": "dispatch",
            "amr_2": "dispatch",
            "amr_3": "dispatch",
            "amr_4": "dispatch",
            "amr_5": "dispatch",
            "claw_0": "fixed_roles",
        },
    ),
    ExampleRun(
        "two-dock",
        "Two docks",
        "Belt faults on a hub floor with two offload pads and a six-robot crew.",
        "Compound",
        "single_conveyor",
        31,
        "plant_hub",
        "coral",
        10,
        {
            "amr_0": "dispatch",
            "amr_1": "dispatch",
            "amr_2": "dispatch",
            "amr_3": "dispatch",
            "amr_4": "greedy_nearest",
            "amr_5": "dispatch",
            "claw_0": "recovery_aware",
        },
    ),
    ExampleRun(
        "express-faults",
        "Express faults",
        "Robot outages on the express floor, with demand still climbing.",
        "Compound",
        "compound_amr_demand",
        47,
        "plant_express",
        "grape",
        10,
        {
            "amr_0": "dispatch",
            "amr_1": "dispatch",
            "amr_2": "dispatch",
            "amr_3": "dispatch",
            "amr_4": "dispatch",
            "amr_5": "dispatch",
            "claw_0": "fixed_roles",
        },
    ),
    ExampleRun(
        "recovery-run",
        "Recovery drill",
        "Scripted fault storm that clears over the second half.",
        "Recovery",
        "recovery_scripted",
        42,
        "plant_compact",
        "lemon",
        10,
        {"amr_0": "dispatch", "amr_1": "dispatch", "claw_0": "recovery_aware"},
    ),
)

EXAMPLES_BY_ID: Final = {entry.id: entry for entry in EXAMPLE_RUNS}
_CACHE: dict[str, dict[str, Any]] = {}


def measure(entry: ExampleRun) -> dict[str, Any]:
    """Run one example headless and report its profit, shipments and product mix."""
    from fleetforge.recording import Recorder, read_episode
    from fleetforge.runner import run_episode
    from fleetforge.scenario.presets import build_scenario, load_scenario

    seeds = {
        "world": entry.seed,
        "events": entry.seed,
        "sensor": entry.seed,
        "controller": entry.seed,
    }
    base = load_scenario(entry.scenario)
    scenario = build_scenario(
        {**base.model_dump(mode="json"), "layout": entry.layout, "seeds": seeds}
    )
    # A plain temp folder with a best-effort cleanup: on Windows a Parquet handle can outlive the
    # read, and TemporaryDirectory would then raise from its cleanup and turn the request into a
    # 500.
    folder = Path(tempfile.mkdtemp(prefix="fleetforge-example-"))
    try:
        recorder = Recorder(runs_dir=folder, validate=False)
        run_episode(scenario, entry.controllers, recorder=recorder)
        summary = read_episode(folder / recorder.episode_id).summary
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    economics = summary.get("economics", {})
    counters = summary.get("counters", {})
    return {
        "profit": int(economics.get("profit", 0)),
        "revenue": int(economics.get("revenue", 0)),
        "cost_total": int(economics.get("cost_total", 0)),
        "shipped": int(counters.get("shipped", 0)),
    }


def example_rows() -> list[dict[str, Any]]:
    """Every example run with its measured profit (measured once per process)."""
    rows: list[dict[str, Any]] = []
    for entry in EXAMPLE_RUNS:
        if entry.id not in _CACHE:
            _CACHE[entry.id] = measure(entry)
        rows.append({**entry.as_row(), **_CACHE[entry.id]})
    return rows


__all__ = ["EXAMPLES_BY_ID", "EXAMPLE_RUNS", "ExampleRun", "example_rows", "measure"]
