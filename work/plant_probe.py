"""Counters and end-of-shift stock per example plant."""
from fleetforge.controllers.registry import make_controllers
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.presets import load_scenario
from fleetforge.sim.simulator import Simulator
from fleetforge.catalogue.entities import agent_names

for plant in ("default_workflow", "plant_l_shape", "plant_wide", "plant_dual_line", "plant_loop"):
    scenario = load_scenario("nominal").model_copy(update={"layout": plant})
    layout = layout_for(plant)
    names = agent_names(len(layout.amr_starts))
    cs = make_controllers(names, "dispatch", 0, layout)
    sim = Simulator(scenario)
    sim.reset()
    while sim.tick < scenario.horizon:
        obs = sim.observations(); masks = sim.masks()
        sim.step({a: c.act(obs[a], masks[a], sim.tick) for a, c in cs.items()})
    w = sim.world
    c = sim.counters()
    print(f"{plant:16s} lanes {len(w.belts)} amrs {len(w.amrs)} arr {c['arrivals']:3d} adm {c['admitted']:3d} "
          f"comb {c['combined']:3d} del {c['delivered']:3d} ship {c['shipped']:3d} rej {c['rejected']:2d} "
          f"drop {c['dropped']:2d} block {c['blocked_moves']:3d} shelf {w.shelf_stock():2d} staging {len(w.staging)} asm {len(w.assembler)}")
