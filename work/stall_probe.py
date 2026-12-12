"""Where does a shift lose product: occupancy and idle time per stage."""

from __future__ import annotations

from fleetforge.controllers.registry import make_controllers
from fleetforge.server.examples import EXAMPLES_BY_ID
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.sim.simulator import Simulator
from fleetforge.catalogue.entities import agent_names

NAME = EXAMPLES_BY_ID["first-shift"]
base = load_scenario(NAME.scenario)
scenario = build_scenario(
    {
        **base.model_dump(mode="json"),
        "layout": NAME.layout,
        "seeds": {
            "world": NAME.seed,
            "events": NAME.seed,
            "sensor": NAME.seed,
            "controller": NAME.seed,
        },
    }
)
layout = layout_for(scenario.layout)
sim = Simulator(scenario)
sim.reset()
names = agent_names(len(layout.amr_starts))
assignment = {agent: NAME.controllers.get(agent, "fixed_roles") for agent in names}
controllers = make_controllers(names, assignment, scenario.seeds.controller, layout)

infeed = belts = staging = assembler = 0
assembler_ready = 0
claw_idle_with_stock = 0
ticks = 0
while sim.tick < scenario.horizon:
    obs = sim.observations()
    masks = sim.masks()
    actions = {agent: controllers[agent].act(obs[agent], masks[agent], sim.tick) for agent in names}
    sim.step(actions)
    world = sim.world
    ticks += 1
    infeed += len(world.infeed)
    belts += sum(world.belt_counts())
    staging += len(world.staging)
    assembler += len(world.assembler)
    if len(world.assembler) >= 2:
        assembler_ready += 1
    if world.claw.phase == 0 and world.output_belt().slots[layout.claw_pick_slot()] >= 0:
        claw_idle_with_stock += 1

print("lanes", len(world.belts), "amrs", len(world.amrs), "ticks", ticks)
print("counters", sim.counters())
print(f"mean infeed {infeed / ticks:.2f} belts {belts / ticks:.2f} staging {staging / ticks:.2f} assembler {assembler / ticks:.2f}")
print(f"assembler had a pair for {assembler_ready} ticks; claw idle with stock {claw_idle_with_stock}")
