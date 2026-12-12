"""Old and new dispatch role policy: shipments and profit on each example plant."""

from __future__ import annotations

from fleetforge.catalogue.economics import build_economics
from fleetforge.catalogue.entities import agent_names
from fleetforge.catalogue.materials import material_price
from fleetforge.controllers.dispatch import PARK_ROLE, SUPPLY_ROLE, TAKE_ROLE, Dispatch
from fleetforge.controllers.registry import FACTORIES, make_controllers
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.presets import load_scenario
from fleetforge.sim.simulator import Simulator


class OldDispatch(Dispatch):
    """Before the fix: every AMR supplies; a spare only appears above the lane count."""

    def _role(self) -> int:
        index = self.agent_index
        if index < len(self.static_map.supply):
            return SUPPLY_ROLE
        if index < len(self.static_map.supply) + 1:
            return TAKE_ROLE
        return PARK_ROLE


def run(layout_id: str) -> tuple[int, int]:
    """Shipments and profit of one headless run on a plant."""
    scenario = load_scenario("nominal").model_copy(update={"layout": layout_id})
    layout = layout_for(layout_id)
    names = agent_names(len(layout.amr_starts))
    controllers = make_controllers(names, "dispatch", 0, layout)
    sim = Simulator(scenario)
    sim.reset()
    holding = 0
    while sim.tick < scenario.horizon:
        obs = sim.observations()
        masks = sim.masks()
        actions = {agent: c.act(obs[agent], masks[agent], sim.tick) for agent, c in controllers.items()}
        sim.step(actions)
        holding += sim.world.shelf_stock()
    revenue = sum(material_price(box.material) for box in sim.world.boxes if box.status == 8)
    economics = build_economics(sim.counters(), revenue, sim.tick, holding)
    return sim.counters()["shipped"], economics["profit"]


def compare(layout_id: str) -> None:
    """Print old and new numbers for one plant."""
    FACTORIES["dispatch"] = OldDispatch
    old = run(layout_id)
    FACTORIES["dispatch"] = Dispatch
    new = run(layout_id)
    print(
        f"{layout_id:18s} old shipped {old[0]:3d} profit {old[1]:6d} | "
        f"new shipped {new[0]:3d} profit {new[1]:6d}"
    )


if __name__ == "__main__":
    for plant in (
        "default_workflow",
        "plant_l_shape",
        "plant_zigzag",
        "plant_dual_line",
        "plant_wide",
        "plant_loop",
        "plant_compact",
        "plant_serpentine",
        "plant_dock",
        "plant_switchback",
    ):
        compare(plant)
