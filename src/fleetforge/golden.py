"""Golden reference traces (docs/07 section 9). Python reference only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fleetforge.catalogue.entities import AGENTS
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.models import Scenario
from fleetforge.scenario.presets import load_scenario
from fleetforge.sim.simulator import Simulator
from fleetforge.version import CATALOGUE_VERSION, SCHEMA_VERSION, SIMULATOR_VERSION
from fleetforge.world.canonical import chain_next, chain_start

GOLDEN_DIR = Path(__file__).resolve().parents[2] / "tests" / "golden"
SAMPLE_EVERY = 100


def scripted_plan(tick: int) -> dict[str, int]:
    """A fixed, deterministic action plan; invalid actions are sanitized by the simulator."""
    cycle = tick % 12
    amr0 = (1, 1, 5, 4, 6, 0, 3, 3, 1, 1, 0, 0)[cycle]
    amr1 = (1, 1, 5, 4, 6, 0, 3, 3, 1, 1, 0, 0)[cycle]
    claw = (1, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0)[cycle]
    return {"amr_0": amr0, "amr_1": amr1, "claw_0": claw}


TRACE_SPECS: list[dict[str, Any]] = [
    {
        "name": "nominal_scripted",
        "scenario": "nominal",
        "controller": "scripted_plan",
        "ticks": 600,
    },
    {
        "name": "nominal_fixed_roles",
        "scenario": "nominal",
        "controller": "fixed_roles",
        "ticks": 600,
    },
    {
        "name": "nominal_greedy_nearest",
        "scenario": "nominal",
        "controller": "greedy_nearest",
        "ticks": 600,
    },
    {
        "name": "nominal_recovery_aware",
        "scenario": "nominal",
        "controller": "recovery_aware",
        "ticks": 600,
    },
    {
        "name": "nominal_random_valid",
        "scenario": "nominal",
        "controller": "random_valid",
        "ticks": 600,
    },
]

PRESETS = (
    "single_conveyor",
    "single_claw",
    "single_amr",
    "single_demand",
    "single_sensor",
    "compound_conveyor_claw",
    "compound_amr_demand",
    "shifted_severe",
    "recovery_scripted",
)
for _preset in PRESETS:
    TRACE_SPECS.append(
        {
            "name": f"{_preset}_fixed_roles",
            "scenario": _preset,
            "controller": "fixed_roles",
            "ticks": 600,
        }
    )


def run_trace(spec: dict[str, Any]) -> dict[str, Any]:
    """Run one golden trace and return its committed shape."""
    scenario: Scenario = load_scenario(str(spec["scenario"]))
    simulator = Simulator(scenario)
    simulator.reset()
    controller = str(spec["controller"])
    controllers = None
    if controller != "scripted_plan":
        controllers = make_controllers(
            AGENTS, controller, scenario.seeds.controller, layout_for(scenario.layout)
        )
    seeds = (
        scenario.seeds.world,
        scenario.seeds.events,
        scenario.seeds.sensor,
        scenario.seeds.controller,
    )
    digest = chain_start(scenario.hash(), seeds)
    samples: list[dict[str, int | str]] = [{"tick": 0, "state_hash": simulator.state_hash()}]
    for tick in range(int(spec["ticks"])):
        if controllers is None:
            actions = scripted_plan(tick)
        else:
            observations = simulator.observations()
            masks = simulator.masks()
            actions = {
                agent: controllers[agent].act(observations[agent], masks[agent], tick)
                for agent in AGENTS
            }
        simulator.step(actions)
        digest = chain_next(digest, simulator.state_hash())
        if simulator.tick % SAMPLE_EVERY == 0:
            samples.append({"tick": simulator.tick, "state_hash": simulator.state_hash()})
    return {
        "schema_version": SCHEMA_VERSION,
        "simulator_version": SIMULATOR_VERSION,
        "catalogue_version": CATALOGUE_VERSION,
        "scenario": spec["scenario"],
        "scenario_hash": scenario.hash(),
        "seeds": scenario.seeds.model_dump(),
        "controller": controller,
        "ticks": int(spec["ticks"]),
        "chain_digest": digest,
        "final_counters": simulator.counters(),
        "samples": samples,
    }


def write_goldens(force: bool = False) -> list[Path]:
    """Write every golden trace; existing files are kept unless ``force``."""
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for spec in TRACE_SPECS:
        path = GOLDEN_DIR / f"{spec['name']}.json"
        if path.exists() and not force:
            continue
        payload = run_trace(spec)
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", "utf-8")
        written.append(path)
    return written


def load_golden(name: str) -> dict[str, Any]:
    return dict(json.loads((GOLDEN_DIR / f"{name}.json").read_text("utf-8")))


__all__ = [
    "GOLDEN_DIR",
    "TRACE_SPECS",
    "load_golden",
    "run_trace",
    "scripted_plan",
    "write_goldens",
]
