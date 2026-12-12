"""Allocation probe: why do AMRs idle and jam on a plant floor?

Prints, for one plant and one controller set: the counters at the end, and for every AMR its
duty, the ticks it stood still, the ticks it repeated the same cell, and the last 40 cells it
stood on, so a jam is visible as a repeated cell.
"""

from __future__ import annotations

import argparse
from collections import Counter

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.sim.simulator import Simulator

KEYS = (
    "arrivals",
    "admitted",
    "rejected",
    "combined",
    "delivered",
    "shipped",
    "blocked_moves",
    "invalid_actions",
    "dropped",
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plant", default="plant_hub")
    parser.add_argument("--controller", default="dispatch")
    parser.add_argument("--ticks", type=int, default=400)
    parser.add_argument("--tail", type=int, default=25)
    args = parser.parse_args()
    base = load_scenario("nominal")
    scenario = build_scenario({**base.model_dump(mode="json"), "layout": args.plant})
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts))
    controllers = make_controllers(names, args.controller, scenario.seeds.controller, layout)
    sim = Simulator(scenario)
    sim.reset()
    cells: dict[str, list[tuple[int, int]]] = {name: [] for name in names if name != "claw_0"}
    still = dict.fromkeys(cells, 0)
    busy = dict.fromkeys(cells, 0)
    picks = dict.fromkeys(cells, 0)
    drops = dict.fromkeys(cells, 0)
    stations = set(layout.pick_cells()) | set(layout.staging_pick_cells()) | set(layout.belt_loads)
    for _ in range(min(args.ticks, scenario.horizon)):
        obs = sim.observations()
        masks = sim.masks()
        actions = {
            name: controllers[name].act(obs[name], masks[name], sim.tick)
            for name in names
        }
        for name in cells:
            cell = (obs[name][1], obs[name][2])
            cells[name].append(cell)
            if actions[name] == 0:
                still[name] += 1
            if actions[name] == 5:
                picks[name] += 1
            if actions[name] == 6:
                drops[name] += 1
            if actions[name] != 0 or cell in stations:
                busy[name] += 1
        sim.step(actions)
    counters = sim.counters()
    print(f"plant {args.plant} controller {args.controller} lanes "
          f"{len(layout.belts)} picks {len(layout.pick_cells())} pads {len(layout.shelf_drops())} "
          f"amrs {len(layout.amr_starts)}")
    print("  " + "  ".join(f"{key}={counters.get(key, 0)}" for key in KEYS))
    print(f"  staging={len(sim.world.staging)} infeed={len(sim.world.infeed)} "
          f"shelf={counters.get('delivered', 0) - counters.get('shipped', 0)}")
    ticks = len(next(iter(cells.values()))) or 1
    print(f"  busy share: {sum(busy.values()) * 100 // (ticks * len(cells))}% of robot ticks")
    for name, trail in cells.items():
        common = Counter(trail).most_common(1)
        print(f"  {name}: busy {busy[name] * 100 // ticks:3d}% moves {len(trail) - still[name]:3d} "
              f"picks {picks[name]:3d} drops {drops[name]:3d} still {still[name]:3d} "
              f"top {common}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
