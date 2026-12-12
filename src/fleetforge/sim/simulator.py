"""The simulator facade: one object owning the world and the episode schedule.

Public surface per docs/09 section 2.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from fleetforge.catalogue.entities import agent_names
from fleetforge.catalogue.targets import TargetSpace
from fleetforge.disruptions.effects import refresh
from fleetforge.disruptions.injection import inject as inject_event
from fleetforge.disruptions.schedule import generate_schedule
from fleetforge.dynamics.masks import masks as compute_masks
from fleetforge.dynamics.tick import apply_tick
from fleetforge.errors import SimulationError
from fleetforge.native.bridge import resolve_backend
from fleetforge.observation.builders import build_observations
from fleetforge.observation.history import History, history_from_rows, remote_snapshot
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.models import Scenario
from fleetforge.world.build import build_initial_world
from fleetforge.world.canonical import state_hash
from fleetforge.world.events import Event
from fleetforge.world.privileged import privileged_vector
from fleetforge.world.snapshot import from_dict, to_dict
from fleetforge.world.state import World


@dataclass(slots=True)
class StepResult:
    """Everything one ``step`` returns (docs/09 section 2)."""

    observations: dict[str, list[int]] = field(default_factory=dict)
    masks: dict[str, list[bool]] = field(default_factory=dict)
    rewards: dict[str, int] = field(default_factory=dict)
    components: dict[str, list[int]] = field(default_factory=dict)
    executed: dict[str, int] = field(default_factory=dict)
    valid: dict[str, bool] = field(default_factory=dict)
    truncated: bool = False
    started: list[int] = field(default_factory=list)
    ended: list[int] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class Simulator:
    """Deterministic headless simulator for one scenario."""

    def __init__(self, scenario: Scenario, backend: str | None = None) -> None:
        self.scenario = scenario
        self.backend = resolve_backend(backend)
        self._world = build_initial_world(scenario)
        self._schedule: list[Event] = []
        self._human_events: list[Event] = []
        self._history = History()
        self._observations: dict[str, list[int]] = {}
        self.reset()

    # -- lifecycle ---------------------------------------------------------
    @property
    def tick(self) -> int:
        return self._world.tick

    @property
    def world(self) -> World:
        """The mutable world, for the recorder and replay of the same process."""
        return self._world

    @property
    def events(self) -> list[Event]:
        """The full event table, scheduled and human."""
        return list(self._schedule)

    def reset(self) -> dict[str, Any]:
        """Return to tick 0, regenerate the schedule and return observations and info."""
        self._world = build_initial_world(self.scenario)
        self._schedule = generate_schedule(self.scenario)
        self._human_events = []
        self._history = History()
        refresh(self._world, self._schedule, 0)
        self._history.push(0, remote_snapshot(self._world))
        self._observations = self._observe_all()
        return {
            "observations": dict(self._observations),
            "masks": self.masks(),
            "info": {"seeds": self.scenario.seeds.model_dump(), "backend": self.backend},
        }

    def step(self, actions: dict[str, int]) -> StepResult:
        """Apply one tick of the given joint action."""
        if self._world.tick >= self.scenario.horizon:
            raise SimulationError(
                f"episode truncated at tick {self.scenario.horizon}; call reset() to run again"
            )
        names = agent_names(len(self._world.amrs))
        unknown = set(actions) - set(names)
        if unknown:
            raise SimulationError(f"unknown agent(s) in actions: {', '.join(sorted(unknown))}")
        outcome = apply_tick(self._world, self.scenario, self.scenario.seeds.world, actions)
        started, ended = refresh(self._world, self._schedule, self._world.tick)
        self._history.push(self._world.tick, remote_snapshot(self._world))
        self._observations = self._observe_all()
        return StepResult(
            observations=dict(self._observations),
            masks=self.masks(),
            rewards=dict(zip(names, outcome.rewards, strict=True)),
            components=dict(zip(names, outcome.components, strict=True)),
            executed=dict(zip(names, outcome.executed, strict=True)),
            valid=dict(zip(names, outcome.valid, strict=True)),
            truncated=outcome.truncated,
            started=started,
            ended=ended,
        )

    # -- inspection --------------------------------------------------------
    def observations(self) -> dict[str, list[int]]:
        """Observations for the current tick."""
        return {agent: list(vector) for agent, vector in self._observations.items()}

    def observe(self, agent: str) -> list[int]:
        """Observation for one agent at the current tick."""
        if agent not in self._observations:
            raise SimulationError(f"unknown agent {agent!r}")
        return list(self._observations[agent])

    def masks(self) -> dict[str, list[bool]]:
        """Action masks for the current tick."""
        return compute_masks(self._world)

    def privileged_state(self) -> list[int]:
        """The ground-truth vector: a fixed prefix, seven integers per belt, four per AMR."""
        return privileged_vector(self._world)

    def state_hash(self) -> str:
        """Current state hash (computed on request, never per tick)."""
        return state_hash(self._world)

    def counters(self) -> dict[str, int]:
        return self._world.counters.as_dict()

    def stage_exits(self) -> tuple[int, int, int, int]:
        """Cumulative stage exit counts: supply, transport, transfer, takeaway."""
        counters = self._world.counters
        return (
            counters.exit_supply,
            counters.exit_transport,
            counters.exit_transfer,
            counters.delivered,
        )

    def active_event_ids(self) -> list[int]:
        return list(self._world.active_events)

    def target_space(self) -> TargetSpace:
        """Event target space of the running world (docs/06 section 3, decision D-037)."""
        return TargetSpace(len(self._world.belts), len(self._world.amrs))

    def load_schedule(self, events: list[Event]) -> None:
        """Replace the schedule with a recorded one and refresh the current tick (replay)."""
        self._schedule = list(events)
        self._human_events = [event for event in events if event.source == "human"]
        refresh(self._world, self._schedule, self._world.tick)
        self._history = History()
        self._history.push(self._world.tick, remote_snapshot(self._world))
        self._observations = self._observe_all()

    # -- human injection ---------------------------------------------------
    def inject_event(
        self,
        type_name: str,
        target_name: str,
        duration: int,
        severity: int | None = None,
        agents: int | None = None,
    ) -> int:
        """Inject a human event at the current tick and refresh overlays immediately."""
        event = inject_event(
            self.scenario,
            self._schedule,
            self._world.tick,
            type_name,
            target_name,
            duration,
            severity,
            agents,
            self.target_space(),
        )
        self._schedule.append(event)
        self._human_events.append(event)
        refresh(self._world, self._schedule, self._world.tick)
        self._observations = self._observe_all()
        return event.event_id

    # -- snapshot ----------------------------------------------------------
    def snapshot(self) -> dict[str, Any]:
        """A self-contained snapshot of state, history, schedule and human events."""
        return {
            "world": to_dict(self._world),
            "history": self._history.as_rows(),
            "schedule": [asdict(event) for event in self._schedule],
            "human_events": [asdict(event) for event in self._human_events],
        }

    def restore(self, snapshot: dict[str, Any]) -> None:
        """Restore a snapshot into this simulator."""
        self._world = from_dict(snapshot["world"], layout_for(self.scenario.layout))
        self._history = history_from_rows(snapshot["history"])
        self._schedule = [Event(**row) for row in snapshot["schedule"]]
        self._human_events = [Event(**row) for row in snapshot["human_events"]]
        self._observations = self._observe_all()

    # -- internals ---------------------------------------------------------
    def _observe_all(self) -> dict[str, list[int]]:
        return build_observations(
            self._world,
            self.scenario,
            self._history,
            self.scenario.seeds.sensor,
            self._active_events(),
        )

    def _active_events(self) -> list[Event]:
        return [event for event in self._schedule if event.onset <= self._world.tick < event.end]

    def clone(self) -> Simulator:
        """An independent simulator restored from this snapshot."""
        other = Simulator(self.scenario, self.backend)
        other.restore(self.snapshot())
        return other


__all__ = ["Simulator", "StepResult"]
