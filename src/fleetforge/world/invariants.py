"""World invariants (docs/04 section 7), used by tests and validators."""

from __future__ import annotations

from fleetforge.catalogue.entities import (
    COUNTER_NAMES,
    SPAWN_CAPACITY,
    STAGING_CAPACITY,
)
from fleetforge.catalogue.materials import ASSEMBLY_CAPACITY
from fleetforge.errors import SimulationError
from fleetforge.world.state import World

HELD_PHASES = (2, 3, 4)


def container_of(world: World, box_id: int) -> set[str]:
    """Every container holding the id (should be exactly one)."""
    found: set[str] = set()
    for index, queue in enumerate(world.infeed_buffers):
        if box_id in queue:
            found.add(f"infeed_{index}")
    if box_id in world.staging:
        found.add("staging")
    if box_id in world.assembler:
        found.add("assembler")
    for index, belt in enumerate(world.belts):
        if box_id in belt.slots:
            found.add(f"belt_{index}")
    for index, claw in enumerate(world.claws):
        if claw.held_box == box_id:
            found.add(f"claw_{index}")
    for processor in world.processors:
        if processor.box == box_id:
            found.add(f"processor_{processor.id}")
    for index, amr in enumerate(world.amrs):
        if amr.carrying == box_id:
            found.add(f"amr_{index}")
    return found


STATUS_CONTAINER = {
    0: "infeed",
    1: "belt",
    2: "claw",
    3: "staging",
    4: "amr",
    7: "assembler",
    10: "processor",
}


def check_invariants(world: World) -> list[str]:
    """Return every violated invariant as a short message; empty means consistent."""
    problems: list[str] = []
    problems.extend(_check_boxes(world))
    problems.extend(_check_containers(world))
    problems.extend(_check_amrs(world))
    problems.extend(_check_claw(world))
    problems.extend(_check_counters(world))
    problems.extend(_check_belts(world))
    return problems


def assert_invariants(world: World) -> None:
    """Raise :class:`SimulationError` on the first violated invariant."""
    problems = check_invariants(world)
    if problems:
        raise SimulationError("; ".join(problems))


def _check_boxes(world: World) -> list[str]:
    problems: list[str] = []
    for index, box in enumerate(world.boxes):
        if box.id != index:
            problems.append(f"box id {box.id} out of order at index {index}")
        if box.status not in range(11):
            problems.append(f"box {box.id} has invalid status {box.status}")
        if box.processed not in (0, 1):
            problems.append(f"box {box.id} has invalid processed flag {box.processed}")
        if box.delivered_tick < -1:
            problems.append(f"box {box.id} has invalid delivered_tick {box.delivered_tick}")
        if box.shipped_tick < -1:
            problems.append(f"box {box.id} has invalid shipped_tick {box.shipped_tick}")
        if box.status == 8 and box.shipped_tick < 0:
            problems.append(f"box {box.id} is shipped without a shipped_tick")
        expected = STATUS_CONTAINER.get(box.status)
        if expected is None:
            if container_of(world, box.id):
                problems.append(f"box {box.id} is terminal but still in a container")
        else:
            found = container_of(world, box.id)
            if expected == "amr":
                containers = {name for name in found if name.startswith("amr_")}
            elif expected == "belt":
                containers = {name for name in found if name.startswith("belt_")}
            elif expected == "infeed":
                containers = {name for name in found if name.startswith("infeed_")}
            elif expected == "claw":
                containers = {name for name in found if name.startswith("claw_")}
            elif expected == "processor":
                containers = {name for name in found if name.startswith("processor_")}
            else:
                containers = found
            if not containers:
                problems.append(f"box {box.id} (status {box.status}) is in no container")
            elif containers != found:
                problems.append(
                    f"box {box.id} status {box.status} disagrees with container {sorted(found)}"
                )
            if len(found) > 1:
                problems.append(f"box {box.id} is in several containers {sorted(found)}")
    return problems


def _check_containers(world: World) -> list[str]:
    problems: list[str] = []
    for index, queue in enumerate(world.infeed_buffers):
        if len(queue) > SPAWN_CAPACITY:
            problems.append(f"infeed_{index} over capacity")
    if len(world.staging) > STAGING_CAPACITY:
        problems.append("staging over capacity")
    if len(world.assembler) > ASSEMBLY_CAPACITY:
        problems.append("assembler over capacity")
    if len(world.belts) != len(world.layout.belts):
        problems.append("belt list disagrees with the layout")
    if len(world.claws) != len(world.layout.claw_specs()):
        problems.append("claw list disagrees with the layout")
    if len(world.processors) != len(world.layout.processors):
        problems.append("refiner list disagrees with the layout")
    seen: dict[int, str] = {}
    places: list[tuple[str, list[int]]] = [
        *((f"infeed_{index}", queue) for index, queue in enumerate(world.infeed_buffers)),
        ("staging", world.staging),
        ("assembler", world.assembler),
        *((f"belt_{index}", belt.slots) for index, belt in enumerate(world.belts)),
        *((f"processor_{processor.id}", [processor.box]) for processor in world.processors),
    ]
    for name, container in places:
        for value in container:
            if value == -1:
                continue
            if value < 0 or value >= len(world.boxes):
                problems.append(f"{name} holds unknown box id {value}")
                continue
            if value in seen:
                problems.append(f"box {value} appears in {seen[value]} and {name}")
            seen[value] = name
    return problems


def _check_amrs(world: World) -> list[str]:
    problems: list[str] = []
    cells = [(amr.x, amr.y) for amr in world.amrs]
    if len(set(cells)) != len(cells):
        problems.append("two AMRs share a cell")
    for index, (x, y) in enumerate(cells):
        if not world.layout.standable(x, y):
            problems.append(f"amr_{index} stands on a non-standable cell ({x},{y})")
        if world.amrs[index].carrying >= len(world.boxes):
            problems.append(f"amr_{index} carries unknown box {world.amrs[index].carrying}")
    return problems


def _check_claw(world: World) -> list[str]:
    problems: list[str] = []
    for index, claw in enumerate(world.claws):
        if claw.phase not in range(5):
            problems.append(f"claw_{index} phase {claw.phase} out of range")
        if claw.timer < 0:
            problems.append(f"claw_{index} timer is negative")
        if claw.phase in HELD_PHASES and claw.held_box < 0:
            problems.append(f"claw_{index} phase implies a held box but held_box is -1")
        if claw.phase not in HELD_PHASES and claw.held_box != -1:
            problems.append(f"claw_{index} holds a box in a phase that forbids it")
    return problems


def _check_counters(world: World) -> list[str]:
    problems: list[str] = []
    counters = world.counters.as_dict()
    for name in COUNTER_NAMES:
        if counters[name] < 0:
            problems.append(f"counter {name} is negative")
    if counters["arrivals"] != counters["admitted"] + counters["rejected"]:
        problems.append("conservation broken: arrivals != admitted + rejected")
    if counters["admitted"] != (
        counters["shipped"] + counters["dropped"] + world.in_system() + counters["combined"]
    ):
        problems.append("conservation broken: admitted != shipped + dropped + combined + in system")
    if counters["combined"] > counters["admitted"]:
        problems.append("combined exceeds admissions")
    consumed = sum(1 for box in world.boxes if box.status == 9)
    if consumed != 2 * counters["combined"]:
        problems.append("consumed raw boxes disagree with the combination count")
    shelf = world.shelf_stock()
    if counters["delivered"] != counters["shipped"] + shelf:
        problems.append("shelf stock disagrees with delivered and shipped")
    if counters["admitted"] + counters["combined"] != len(world.boxes):
        problems.append("admitted + combined disagrees with the box list length")
    return problems


def _check_belts(world: World) -> list[str]:
    problems: list[str] = []
    for index, belt in enumerate(world.belts):
        name = f"belt_{index}"
        expected = len(world.layout.belt(index).path)
        if len(belt.slots) != expected:
            problems.append(f"{name} does not have {expected} slots")
        if not 0 <= belt.speed <= 1000:
            problems.append(f"{name} speed {belt.speed} outside 0..1000")
        if belt.progress < 0:
            problems.append(f"{name} progress is negative")
    for processor in world.processors:
        if processor.box >= len(world.boxes):
            problems.append(f"refiner {processor.id} holds unknown box {processor.box}")
        if not processor.broken and processor.timer < 0:
            problems.append(f"refiner {processor.id} has a negative timer")
    return problems


__all__ = ["assert_invariants", "check_invariants", "container_of"]
