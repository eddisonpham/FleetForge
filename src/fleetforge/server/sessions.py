"""Live simulation sessions with an async tick loop (docs/09 section 7)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import WebSocket

from fleetforge.catalogue.economics import build_economics
from fleetforge.catalogue.entities import EVENT_TYPE_NAMES, agent_names
from fleetforge.catalogue.materials import material_price
from fleetforge.controllers.registry import SOURCES, make_controllers
from fleetforge.errors import FleetForgeError, InjectionError
from fleetforge.recording import Recorder, runs_directory
from fleetforge.scenario.layouts import layout_for, layout_from_dict, register_layout
from fleetforge.scenario.models import Scenario, Seeds, severity_range
from fleetforge.scenario.presets import build_scenario, load_scenario
from fleetforge.server.protocol import SessionRequest, layout_payload
from fleetforge.sim.simulator import Simulator
from fleetforge.version import ASSUMPTIONS_NOTE

SPEEDS = (1, 2, 5, 10, 30)
MAX_SESSIONS = 8
IDLE_LIMIT = 30 * 60
MAX_INJECT_TICKS = 600
MAX_INJECT_SEVERITY = 5000

LOGGER = logging.getLogger("fleetforge.server.sessions")


def _as_int(value: Any, low: int, high: int) -> int:
    """Parse an integer and clamp it into range; a non-integer raises ValueError."""
    number = int(value)
    return max(low, min(high, number))


def _with_requested_layout(scenario: Scenario, requested: dict[str, Any] | str | None) -> Scenario:
    """Apply a built-in layout id or a client layout document to a scenario."""
    if isinstance(requested, str):
        return build_scenario(
            {**scenario.model_dump(mode="json"), "layout": layout_for(requested).id}
        )
    if requested is not None:
        return build_scenario(
            {
                **scenario.model_dump(mode="json"),
                "layout": register_layout(layout_from_dict(requested)),
            }
        )
    return scenario


@dataclass
class Session:
    """One live episode with controllers, human input and a recorder."""

    session_id: str
    scenario: Scenario
    backend: str
    controllers_spec: dict[str, str]
    human_wait: bool
    runs_dir: Path
    simulator: Simulator = field(init=False)
    recorder: Recorder = field(init=False)
    controllers: dict[str, Any] = field(init=False)
    agents: tuple[str, ...] = field(default_factory=tuple)
    human_agents: set[str] = field(default_factory=set)
    pending: dict[str, int] = field(default_factory=dict)
    subscribers: set[WebSocket] = field(default_factory=set)
    running: bool = False
    speed: int = 5
    last_active: float = field(default_factory=time.monotonic)
    saved_episode: str | None = None
    saved_path: Path | None = None
    holding_ticks: int = 0
    closed_for_edits: bool = False
    _task: asyncio.Task[None] | None = None
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _save_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def __post_init__(self) -> None:
        self.simulator = Simulator(self.scenario, self.backend)
        self.simulator.reset()
        layout = layout_for(self.scenario.layout)
        self.agents = agent_names(len(layout.amr_starts), len(layout.claw_specs()))
        self.human_agents = {a for a, c in self.controllers_spec.items() if c == "human"}
        self.recorder = Recorder(runs_dir=self.runs_dir)
        self.recorder.begin(
            self.scenario, self.simulator, self.controllers_spec, self.controller_sources()
        )

    def agent_names(self) -> tuple[str, ...]:
        """Agent ids for this session's fleet (layout order, then the claw)."""
        return self.agents

    def controller_sources(self) -> dict[str, str]:
        return {
            agent: SOURCES.get(controller_id, "scripted")
            for agent, controller_id in self.controllers_spec.items()
        }

    # -- payloads ----------------------------------------------------------
    def hello(self) -> dict[str, Any]:
        return {
            "type": "hello",
            "session_id": self.session_id,
            "layout": layout_payload(layout_for(self.scenario.layout)),
            "scenario": {
                "name": self.scenario.name,
                "tier": self.scenario.tier,
                "horizon": self.scenario.horizon,
                "observation_level": self.scenario.observation_level,
                "seeds": self.scenario.seeds.model_dump(),
                "hash": self.scenario.hash(),
            },
            "agents": list(self.agent_names()),
            "controllers": dict(self.controllers_spec),
            "human_agents": sorted(self.human_agents),
            "speed": self.speed,
            "human_wait": self.human_wait,
            "backend": self.simulator.backend,
            "assumptions_note": ASSUMPTIONS_NOTE,
        }

    def status(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "tick": self.simulator.tick,
            "running": self.running,
            "speed": self.speed,
            "human_agents": sorted(self.human_agents),
            "waiting_for": sorted(self.human_agents - set(self.pending)) if self.running else [],
            "saved_episode": self.saved_episode,
            "economics": self.economics(),
        }

    def economics(self) -> dict[str, Any]:
        """Revenue, costs and net profit for the episode so far (docs/04 section 9.5)."""
        world = self.simulator.world
        revenue = sum(material_price(box.material) for box in world.boxes if box.status == 8)
        return build_economics(
            world.counters.as_dict(), revenue, self.simulator.tick, self.holding_ticks
        )

    def products(self) -> dict[str, int]:
        """Products made so far, one count per recipe (docs/04 section 9.1)."""
        return self.simulator.world.product_counts()

    def box_materials(self) -> dict[str, int]:
        """Material of every box still inside the building, so the viewer colours each box."""
        world = self.simulator.world
        return {str(box.id): box.material for box in world.boxes if box.status not in (6, 8, 9)}

    def current_frame(self) -> dict[str, Any]:
        masks = self.simulator.masks()
        return self._frame([], {}, {}, {a: masks[a] for a in self.agent_names()})

    def _frame(
        self,
        events_new: list[dict[str, Any]],
        actions: dict[str, Any],
        rewards: dict[str, int],
        masks: dict[str, list[bool]],
    ) -> dict[str, Any]:
        """One frame: the privileged state plus what the viewer needs to draw it."""
        return {
            "type": "frame",
            "economics": self.economics(),
            "products": self.products(),
            "box_materials": self.box_materials(),
            "tick": self.simulator.tick,
            "state": self.simulator.privileged_state(),
            "active_events": self.simulator.active_event_ids(),
            "events_new": events_new,
            "actions": actions,
            "rewards": rewards,
            "masks": masks,
            "done": self.simulator.tick >= self.scenario.horizon,
        }

    # -- loop --------------------------------------------------------------
    async def play(self) -> None:
        if self.running:
            return
        if self.simulator.tick >= self.scenario.horizon:
            return
        self.running = True
        self._task = asyncio.create_task(self._loop())

    async def pause(self) -> None:
        self.running = False
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def _loop(self) -> None:
        while self.running and self.simulator.tick < self.scenario.horizon:
            if self.human_wait and self.human_agents - set(self.pending):
                await asyncio.sleep(0.02)
                continue
            await self.tick_once()
            await asyncio.sleep(1 / max(self.speed, 1))
        self.running = False
        await self.broadcast({"type": "ended", "tick": self.simulator.tick, "save_available": True})

    async def tick_once(self) -> dict[str, Any]:
        async with self._lock:
            observations = self.simulator.observations()
            masks = self.simulator.masks()
            actions: dict[str, int] = {}
            for agent in self.agent_names():
                if agent in self.human_agents:
                    actions[agent] = self.pending.pop(agent, 0)
                else:
                    actions[agent] = self.controllers[agent].act(
                        observations[agent], masks[agent], self.simulator.tick
                    )
            result = self.simulator.step(actions)
            self.holding_ticks += self.simulator.world.shelf_stock()
            self.recorder.record_step(self.simulator, observations, masks, actions, result)
            space = self.simulator.target_space()
            new_events = [
                event.as_row(space)
                for event in self.simulator.events
                if event.event_id in result.started
            ]
            frame = self._frame(
                new_events,
                {
                    agent: {
                        "action": int(actions[agent]),
                        "executed": int(result.executed[agent]),
                        "valid": bool(result.valid[agent]),
                        "source": self.controllers_spec[agent],
                    }
                    for agent in self.agent_names()
                },
                dict(result.rewards),
                {agent: result.masks[agent] for agent in self.human_agents},
            )
        await self.broadcast(frame)
        return frame

    # -- commands ----------------------------------------------------------
    async def handle(self, message: dict[str, Any]) -> None:
        """Apply one command. A bad command replies with an error; it never drops a socket."""
        self.last_active = time.monotonic()
        try:
            await self._dispatch(message)
        except (TypeError, ValueError) as exc:
            await self.send_error("bad_message", f"bad message: {exc}")
        except Exception:  # noqa: BLE001
            LOGGER.exception("command failed: %r", message.get("type"))
            await self.send_error("internal", "the server could not apply that command")

    async def _dispatch(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        if kind == "play":
            if self.closed_for_edits:
                await self.send_error("finished", "the episode is saved; reset to run again")
                return
            if self.simulator.tick >= self.scenario.horizon:
                await self.send_error("finished", "the episode is complete; reset to run again")
                return
            await self.play()
        elif kind == "pause":
            await self.pause()
        elif kind == "step":
            if self.closed_for_edits:
                await self.send_error("finished", "the episode is saved; reset to run again")
                return
            if self.simulator.tick >= self.scenario.horizon:
                await self.send_error("finished", "the episode is complete; reset to run again")
                return
            if not self.running:
                await self.tick_once()
        elif kind == "set_speed":
            speed = _as_int(message.get("speed", self.speed), 1, 1000)
            if speed not in SPEEDS:
                await self.send_error("bad_speed", f"speed must be one of {SPEEDS}")
                return
            self.speed = speed
        elif kind == "take_control":
            await self.take_control(str(message.get("agent", "")))
        elif kind == "release_control":
            await self.release_control(str(message.get("agent", "")))
        elif kind == "human_action":
            agent = str(message.get("agent", ""))
            if agent not in self.agent_names():
                await self.send_error("bad_agent", agent)
                return
            if agent not in self.human_agents:
                await self.send_error(
                    "not_yours", f"{agent} is under a controller; take control first"
                )
                return
            self.pending[agent] = _as_int(message.get("action", 0), 0, 63)
        elif kind == "inject_event":
            await self.inject(message)
        elif kind == "reset":
            await self.reset(message.get("seeds") or {})
        elif kind == "save":
            await self.save()
        else:
            await self.send_error("bad_command", f"unknown command {kind!r}")

    async def take_control(self, agent: str) -> None:
        if agent not in self.agent_names():
            await self.send_error("bad_agent", agent)
            return
        self.human_agents.add(agent)
        self.controllers_spec[agent] = "human"
        self.recorder.controller_ids[agent] = "human"
        self.recorder.controller_sources[agent] = "human"
        await self.broadcast({"type": "control", "agent": agent, "controller": "human"})

    async def release_control(self, agent: str) -> None:
        if agent in self.human_agents:
            self.human_agents.discard(agent)
            self.pending.pop(agent, None)
            self.controllers_spec[agent] = "fixed_roles"
            self.recorder.controller_ids[agent] = "fixed_roles"
            self.recorder.controller_sources[agent] = "scripted"
            self.controllers[agent] = make_controllers(
                (agent,), "fixed_roles", 0, layout_for(self.scenario.layout)
            )[agent]
            await self.broadcast({"type": "control", "agent": agent, "controller": "fixed_roles"})

    async def inject(self, message: dict[str, Any]) -> None:
        try:
            type_name = str(message.get("type_name", message.get("event_type", "")))
            severity = message.get("severity")
            agents = message.get("agents")
            event_id = self.simulator.inject_event(
                type_name,
                str(message.get("target", "")),
                _as_int(message.get("duration", 20), 1, MAX_INJECT_TICKS),
                None if severity is None else self._severity(type_name, severity),
                None if agents is None else _as_int(agents, 1, len(self.simulator.world.amrs)),
            )
        except InjectionError as exc:
            await self.broadcast({"type": "event_rejected", "reason": exc.reason})
            return
        self.recorder.observe_state(self.simulator)
        event = next(event for event in self.simulator.events if event.event_id == event_id)
        await self.broadcast(
            {
                "type": "injected",
                "event": event.as_row(self.simulator.target_space()),
                "active_events": self.simulator.active_event_ids(),
            }
        )

    def _severity(self, type_name: str, raw: Any) -> int:
        """Clamp a typed severity into the band this event type accepts."""
        number = _as_int(raw, 0, MAX_INJECT_SEVERITY)
        if type_name in EVENT_TYPE_NAMES:
            low, high = severity_range(EVENT_TYPE_NAMES.index(type_name))
            number = max(low, min(high, number))
        return number

    async def reset(self, seeds: dict[str, Any]) -> None:
        await self.pause()
        self.closed_for_edits = False
        self.saved_episode = None
        if seeds:
            updates = {
                "seeds": Seeds(
                    world=int(seeds.get("world", self.scenario.seeds.world)),
                    events=int(seeds.get("events", self.scenario.seeds.events)),
                    sensor=int(seeds.get("sensor", self.scenario.seeds.sensor)),
                    controller=int(seeds.get("controller", self.scenario.seeds.controller)),
                )
            }
            self.scenario = self.scenario.model_copy(update=updates)
        self.simulator = Simulator(self.scenario, self.backend)
        self.simulator.reset()
        layout = layout_for(self.scenario.layout)
        self.agents = agent_names(len(layout.amr_starts), len(layout.claw_specs()))
        self.holding_ticks = 0
        self.pending.clear()
        self.recorder = Recorder(runs_dir=self.runs_dir)
        self.recorder.begin(
            self.scenario, self.simulator, self.controllers_spec, self.controller_sources()
        )
        await self.broadcast(self.hello())
        await self.broadcast(self.current_frame())

    async def save(self) -> str:
        """Write the episode once. A second save returns the same id and writes nothing."""
        async with self._save_lock:
            if self.saved_episode is None:
                await self.pause()
                path = self.recorder.finish(self.simulator)
                self.saved_episode = path.name
                self.saved_path = path
                self.closed_for_edits = True
        assert self.saved_episode is not None
        await self.broadcast(
            {
                "type": "saved",
                "episode_id": self.saved_episode,
                "path": str(self.saved_path),
            }
        )
        return self.saved_episode

    # -- transport ---------------------------------------------------------
    async def broadcast(self, payload: dict[str, Any]) -> None:
        for socket in list(self.subscribers):
            try:
                await socket.send_json(payload)
            except Exception:  # noqa: BLE001
                self.subscribers.discard(socket)

    async def send_error(self, code: str, detail: str) -> None:
        await self.broadcast({"type": "error", "code": code, "detail": detail})

    def close(self) -> None:
        self.running = False
        if self._task is not None:
            self._task.cancel()
            self._task = None


class SessionManager:
    """Holds up to eight sessions, discarding idle ones."""

    def __init__(self, runs_dir: Path | None = None) -> None:
        self.runs_dir = runs_dir or runs_directory()
        self.sessions: dict[str, Session] = {}

    def prune_idle(self) -> int:
        """Drop sessions idle past the limit; returns how many were closed."""
        now = time.monotonic()
        stale = [
            session_id
            for session_id, session in self.sessions.items()
            if now - session.last_active > IDLE_LIMIT
        ]
        for session_id in stale:
            self.remove(session_id)
        return len(stale)

    def create(self, request: SessionRequest) -> Session:
        self.prune_idle()
        if len(self.sessions) >= MAX_SESSIONS:
            raise FleetForgeError("too many sessions (limit 8)")
        overrides: dict[str, Any] = dict(request.overrides)
        if request.observation_level is not None:
            overrides["observation_level"] = request.observation_level
        if request.seeds:
            overrides["seeds"] = request.seeds
        scenario = _with_requested_layout(
            load_scenario(request.scenario, overrides or None), request.layout
        )
        layout = layout_for(scenario.layout)
        assignment = scenario.controllers_for_agents(
            len(layout.amr_starts), len(layout.claw_specs())
        )
        if request.controllers:
            assignment.update(request.controllers)
        session = Session(
            session_id=uuid.uuid4().hex[:12],
            scenario=scenario,
            backend=request.backend,
            controllers_spec=assignment,
            human_wait=request.human_wait,
            runs_dir=self.runs_dir,
        )
        session.controllers = make_controllers(
            agent_names(len(layout.amr_starts), len(layout.claw_specs())),
            assignment,
            scenario.seeds.controller,
            layout,
        )
        self.sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> Session | None:
        session = self.sessions.get(session_id)
        if session is None:
            return None
        if time.monotonic() - session.last_active > IDLE_LIMIT:
            session.close()
            del self.sessions[session_id]
            return None
        return session

    def remove(self, session_id: str) -> bool:
        session = self.sessions.pop(session_id, None)
        if session is None:
            return False
        session.close()
        return True


__all__ = ["MAX_SESSIONS", "SPEEDS", "Session", "SessionManager"]
