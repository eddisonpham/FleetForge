"""The example runs of the viewer, with their measured net profit (docs/10, B-013).

One definition site for the examples: the viewer reads this list from ``GET /api/examples``. The
list is a ladder. Each run adds one factory idea: one line, a second line, a second spawn point
and a merge, refiners, two claws, six robots, three spawn points, then fault recovery. The profit
of a run is measured once per process by replaying its scenario, layout, seed and controllers
headless for the preset horizon, then cached.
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


def _crew(amrs: int, claws: int = 1, controller: str = "dispatch") -> dict[str, str]:
    """A controller for every AMR and every claw station of a floor."""
    crew = {f"amr_{index}": controller for index in range(amrs)}
    crew.update({f"claw_{index}": "fixed_roles" for index in range(claws)})
    return crew


EXAMPLE_RUNS: Final = (
    ExampleRun(
        "first-shift",
        "1 · Single line",
        "One spawn point, one conveyor, one claw. Watch the four-stage loop first.",
        "Basics",
        "nominal",
        7,
        "plant_starter",
        "sunny",
        5,
        _crew(2),
    ),
    ExampleRun(
        "l-shape",
        "2 · Two conveyors",
        "A second conveyor turns the line and adds a taker post. Four robots.",
        "Basics",
        "nominal",
        5,
        "plant_l_shape",
        "mint",
        5,
        _crew(4),
    ),
    ExampleRun(
        "twin-feed",
        "3 · Two spawn points",
        "Two package sprints feed two lanes that merge into one line. First collision rule.",
        "Merge",
        "nominal",
        13,
        "plant_hub",
        "sky",
        10,
        _crew(4),
    ),
    ExampleRun(
        "refinery-run",
        "4 · Refiners on both lanes",
        "Each lane has a refiner. Refined boxes skip the assembler and go straight to storage.",
        "Refine",
        "single_conveyor",
        17,
        "plant_refinery",
        "lemon",
        10,
        _crew(4),
    ),
    ExampleRun(
        "machine-faults",
        "5 · Machine shutdown",
        "Scripted refiner breakdowns stall their lanes, then a belt jam hits the merge.",
        "Faults",
        "machine_faults",
        3,
        "plant_refinery",
        "coral",
        10,
        _crew(4),
    ),
    ExampleRun(
        "dual-claw",
        "6 · Two claws",
        "Four lanes merge in pairs and end at two claw stations with two staging takers.",
        "2 claws",
        "nominal",
        23,
        "plant_express",
        "grape",
        10,
        _crew(6, 2),
    ),
    ExampleRun(
        "express-rush",
        "7 · Six robots, demand surge",
        "The express floor with a demand surge and one robot offline.",
        "Stress",
        "compound_amr_demand",
        29,
        "plant_express",
        "sky",
        10,
        _crew(6, 2),
    ),
    ExampleRun(
        "mega-shift",
        "8 · Three spawns, severe shift",
        "Three spawn points, four lanes, two refiners and two claws, under severe faults.",
        "Factory",
        "shifted_severe",
        31,
        "plant_mega",
        "grape",
        10,
        _crew(6, 2),
    ),
    ExampleRun(
        "recovery",
        "9 · Recovery drill",
        "The largest floor with a fault storm that clears in the second half.",
        "Recovery",
        "recovery_scripted",
        43,
        "plant_mega",
        "lemon",
        10,
        _crew(6, 2),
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
