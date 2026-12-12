"""Smoke check: materials, assembly, van, economics and invariants on every scenario."""

from __future__ import annotations

from fleetforge.catalogue.entities import agent_names
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.presets import list_presets, load_scenario
from fleetforge.sim.simulator import Simulator
from fleetforge.world.invariants import check_invariants


def run(name: str, ticks: int) -> dict[str, int]:
    scenario = load_scenario(name, {"seeds": {"world": 7}, "horizon": ticks})
    sim = Simulator(scenario, "py")
    layout = layout_for(scenario.layout)
    names = agent_names(len(layout.amr_starts))
    controllers = make_controllers(names, "fixed_roles", 0, layout)
    for _ in range(ticks):
        obs = sim.observations()
        masks = sim.masks()
        actions = {a: controllers[a].act(obs[a], masks[a], sim.tick) for a in names}
        sim.step(actions)
        problems = check_invariants(sim.world)
        if problems:
            raise SystemExit(f"{name} tick {sim.tick}: {problems[:3]}")
    return sim.counters()


def main() -> None:
    for name in [row["name"] for row in list_presets()]:
        counters = run(name, 300)
        print(
            f"{name:24s} admitted {counters['admitted']:3d} combined {counters['combined']:3d} "
            f"delivered {counters['delivered']:3d} shipped {counters['shipped']:3d} "
            f"dropped {counters['dropped']:3d}"
        )


if __name__ == "__main__":
    main()
