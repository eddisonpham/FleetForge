"""Agent liveness diagnostics: where controllers stop making progress.

The simulator only checks conservation (docs/04 section 7), so a plant can freeze while every
invariant still holds: an AMR holding a box with no reachable drop, or a queue that blocks a
one-cell corridor forever. This tool measures those cases headlessly so a fix can be judged on
numbers instead of a hunch.

Usage::

    uv run python scripts/diagnose.py
    uv run python scripts/diagnose.py --controllers greedy_nearest --ticks 400
    uv run python scripts/diagnose.py --plant plant_serpentine --json
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.base import static_map_for
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.plants import PLANT_LAYOUTS
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.sim.simulator import Simulator

STUCK_RUN = 120


@dataclass(slots=True)
class AgentTrace:
    """Per-agent progress counters for one episode."""

    moves: int = 0
    waits: int = 0
    longest_wait: int = 0
    carrying_ticks: int = 0
    zero_action_while_carrying: int = 0


@dataclass(slots=True)
class Report:
    """One plant and controller combination."""

    plant: str
    controller: str
    amrs: int
    delivered: int
    blocked_moves: int
    frozen: int
    unreachable: list[str] = field(default_factory=list)
    agents: dict[str, AgentTrace] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        return {
            "plant": self.plant,
            "controller": self.controller,
            "amrs": self.amrs,
            "delivered": self.delivered,
            "blocked_moves": self.blocked_moves,
            "frozen": self.frozen,
            "unreachable": self.unreachable,
            "agents": {
                name: {
                    "moves": trace.moves,
                    "waits": trace.waits,
                    "longest_wait": trace.longest_wait,
                    "carrying_ticks": trace.carrying_ticks,
                    "zero_action_while_carrying": trace.zero_action_while_carrying,
                }
                for name, trace in self.agents.items()
            },
        }


def scenario_for(plant: str):
    """The nominal scenario retargeted at one plant layout."""
    base = load_scenario("nominal")
    return build_scenario({**base.model_dump(mode="json"), "layout": plant})


def unreachable_goals(plant: str) -> list[str]:
    """Goal cells with no navigation field, i.e. unreachable from any standable cell."""
    layout = layout_for(plant)
    static = static_map_for(layout)
    missing = [name for name, field_map in static.fields.items() if not field_map]
    starts_missing = [
        f"start_{index}"
        for index, start in enumerate(layout.amr_starts)
        if any(name not in missing and start not in static.fields[name] for name in static.fields)
    ]
    return missing + starts_missing


def run(plant: str, controller: str, ticks: int) -> Report:
    """Step one plant with one controller set and collect liveness counters."""
    scenario = scenario_for(plant)
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts), len(layout.claw_specs()))
    controllers = make_controllers(names, controller, scenario.seeds.controller, layout)
    simulator = Simulator(scenario)
    simulator.reset()
    traces = {name: AgentTrace() for name in names if not name.startswith("claw_")}
    runs = dict.fromkeys(traces, 0)
    frozen = 0
    horizon = min(ticks, scenario.horizon)
    for _ in range(horizon):
        observations = simulator.observations()
        masks = simulator.masks()
        actions = {
            agent: controllers[agent].act(observations[agent], masks[agent], simulator.tick)
            for agent in names
        }
        for name, trace in traces.items():
            action = actions[name]
            carrying = observations[name][3] != 0
            if carrying:
                trace.carrying_ticks += 1
            if action == 0:
                runs[name] += 1
                trace.waits += 1
                trace.longest_wait = max(trace.longest_wait, runs[name])
                if carrying:
                    trace.zero_action_while_carrying += 1
            else:
                runs[name] = 0
                trace.moves += 1
        simulator.step(actions)
    counters = simulator.counters()
    for trace in traces.values():
        if trace.longest_wait >= STUCK_RUN and trace.zero_action_while_carrying > 0:
            frozen += 1
    return Report(
        plant=plant,
        controller=controller,
        amrs=len(traces),
        delivered=counters.get("delivered", 0),
        blocked_moves=counters.get("blocked_moves", 0),
        frozen=frozen,
        unreachable=unreachable_goals(plant),
        agents=traces,
    )


def main() -> int:
    """Run the diagnostics and print a table or JSON."""
    parser = argparse.ArgumentParser(description="Agent liveness diagnostics")
    parser.add_argument("--plant", default="all", help="plant layout id, or 'all'")
    parser.add_argument("--controllers", default="fixed_roles,greedy_nearest,recovery_aware")
    parser.add_argument("--ticks", type=int, default=400)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    plants = list(PLANT_LAYOUTS) if args.plant == "all" else [args.plant]
    controllers = [item.strip() for item in args.controllers.split(",") if item.strip()]
    reports = [run(plant, controller, args.ticks) for plant in plants for controller in controllers]
    if args.json:
        print(json.dumps([report.as_dict() for report in reports], indent=2))
        return 0
    print(f"{'plant':18} {'controller':16} {'amrs':>4} {'deliv':>6} {'blocked':>8} {'frozen':>7}")
    for report in reports:
        print(
            f"{report.plant:18} {report.controller:16} {report.amrs:4d} "
            f"{report.delivered:6d} {report.blocked_moves:8d} {report.frozen:7d}"
        )
        if report.unreachable:
            print(f"  unreachable: {', '.join(report.unreachable)}")
        for name, trace in report.agents.items():
            if trace.longest_wait >= STUCK_RUN:
                print(
                    f"  {name}: longest wait {trace.longest_wait} ticks, "
                    f"carrying {trace.carrying_ticks}, zero-action while carrying "
                    f"{trace.zero_action_while_carrying}"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
