"""The recorder: in-memory capture, atomic episode folder writing (docs/07 section 5)."""

from __future__ import annotations

import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from fleetforge.catalogue.entities import CONTROLLER_SOURCES, agent_names
from fleetforge.disruptions.injection import sort_events
from fleetforge.recording.index import record_episode
from fleetforge.recording.schema import (
    AGENT_STEPS_SCHEMA,
    BOXES_SCHEMA,
    EVENTS_SCHEMA,
    TRAJECTORY_SCHEMA,
)
from fleetforge.recording.summary import build_summary
from fleetforge.scenario.layouts import layout_for, layout_to_dict
from fleetforge.scenario.models import Scenario
from fleetforge.scenario.presets import scenario_to_yaml
from fleetforge.sim.simulator import Simulator, StepResult
from fleetforge.version import (
    ASSUMPTIONS_NOTE,
    CATALOGUE_VERSION,
    REWARD_SPEC,
    SCHEMA_VERSION,
    SIMULATOR_VERSION,
)
from fleetforge.world.canonical import chain_next, chain_start


def runs_directory() -> Path:
    """Run folder: ``FLEETFORGE_RUNS_DIR`` or ``runs/``."""
    return Path(os.environ.get("FLEETFORGE_RUNS_DIR", "runs"))


class Recorder:
    """Captures one episode in memory and writes it once at the end."""

    def __init__(self, runs_dir: Path | str | None = None, validate: bool = True) -> None:
        self.runs_dir = Path(runs_dir) if runs_dir is not None else runs_directory()
        # Benchmarks skip the write-time shallow pass; the episode still validates later.
        self.validate = validate
        self.scenario: Scenario | None = None
        self.controller_ids: dict[str, str] = {}
        self.controller_sources: dict[str, str] = {}
        self.state_rows: dict[int, dict[str, Any]] = {}
        self.agent_rows: list[dict[str, Any]] = []
        self.human_involved = False
        self.episode_id: str = ""
        self.path: Path | None = None

    # -- capture -----------------------------------------------------------
    def begin(
        self,
        scenario: Scenario,
        simulator: Simulator,
        controller_ids: dict[str, str],
        controller_sources: dict[str, str] | None = None,
    ) -> None:
        self.scenario = scenario
        self.controller_ids = dict(controller_ids)
        self.controller_sources = dict(controller_sources or {}) or {
            agent: CONTROLLER_SOURCES.get(controller_id, "scripted")
            for agent, controller_id in self.controller_ids.items()
        }
        self.state_rows = {}
        self.agent_rows = []
        self.agents = agent_names(len(simulator.world.amrs), len(simulator.world.claws))
        self.observe_state(simulator)

    def observe_state(self, simulator: Simulator, state_hash: str | None = None) -> None:
        """Capture (or refresh) the trajectory row for the current tick.

        ``state_hash`` lets the runner hand over the hash it already computed for the chain, so
        a recorded episode hashes each tick once instead of twice.
        """
        self.state_rows[simulator.tick] = {
            "tick": simulator.tick,
            "state_hash": state_hash if state_hash is not None else simulator.state_hash(),
            "state": simulator.privileged_state(),
            "active_events": simulator.active_event_ids(),
        }

    def record_step(
        self,
        simulator: Simulator,
        observations: dict[str, list[int]],
        masks: dict[str, list[bool]],
        actions: dict[str, int],
        result: StepResult,
        state_hash: str | None = None,
    ) -> None:
        tick = simulator.tick - 1
        for agent in self.agents:
            controller_id = self.controller_ids.get(agent, "fixed_roles")
            source = self.controller_sources.get(agent, "scripted")
            if source == "human":
                self.human_involved = True
            self.agent_rows.append(
                {
                    "tick": tick,
                    "agent": agent,
                    "obs": observations[agent],
                    "mask": masks[agent],
                    "action": actions[agent],
                    "action_valid": bool(result.valid[agent]),
                    "action_executed": result.executed[agent],
                    "action_source": source,
                    "controller_id": controller_id,
                    "reward": result.rewards[agent],
                    "reward_components": result.components[agent],
                    "next_obs": result.observations[agent],
                    "terminated": False,
                    "truncated": bool(result.truncated),
                }
            )
        self.observe_state(simulator, state_hash)

    # -- writing -----------------------------------------------------------
    def finish(self, simulator: Simulator) -> Path:
        if self.scenario is None:
            raise RuntimeError("recorder.begin was not called")
        if simulator.tick not in self.state_rows:
            self.observe_state(simulator)
        state_rows = [self.state_rows[tick] for tick in sorted(self.state_rows)]
        digest = self._chain_digest(state_rows)
        space = simulator.target_space()
        event_rows = [event.as_row(space) for event in sort_events(simulator.events)]
        if any(row["source"] == "human" for row in event_rows):
            self.human_involved = True
        box_rows = _box_rows(simulator)
        summary = build_summary(state_rows, self.agent_rows, event_rows, box_rows, digest)
        self.episode_id = f"{self.scenario.name}-{digest[:10]}"
        target = self.runs_dir / self.episode_id
        self.path = target
        if target.is_dir() and (target / "layout.json").is_file():
            return target
        if target.is_dir():
            # An incomplete episode from an interrupted save must be rebuilt, not reused.
            shutil.rmtree(target)
        manifest = self._manifest(simulator, digest)
        temporary = self.runs_dir / f".tmp-{self.episode_id}-{os.getpid()}"
        if temporary.exists():
            shutil.rmtree(temporary)
        temporary.mkdir(parents=True)
        try:
            _write_json(temporary / "manifest.json", manifest)
            (temporary / "scenario.yaml").write_text(scenario_to_yaml(self.scenario), "utf-8")
            _write_json(
                temporary / "layout.json",
                layout_to_dict(layout_for(self.scenario.layout)),
            )
            _write_table(temporary / "trajectory.parquet", TRAJECTORY_SCHEMA, state_rows)
            _write_table(temporary / "agent_steps.parquet", AGENT_STEPS_SCHEMA, self.agent_rows)
            _write_table(temporary / "events.parquet", EVENTS_SCHEMA, event_rows)
            _write_table(temporary / "boxes.parquet", BOXES_SCHEMA, box_rows)
            _write_json(temporary / "summary.json", summary)
            _write_json(
                temporary / "validation.json",
                {"ok": True, "level": "shallow", "checks": [], "errors": []},
            )
            if self.validate:
                from fleetforge.recording.validators import validate_shallow

                report = validate_shallow(temporary)
            else:
                report = {"ok": True, "level": "skipped", "checks": [], "errors": []}
            _write_json(temporary / "validation.json", report)
            temporary.rename(target)
        except Exception:
            shutil.rmtree(temporary, ignore_errors=True)
            raise
        record_episode(target)
        return target

    def _chain_digest(self, state_rows: list[dict[str, Any]]) -> str:
        assert self.scenario is not None
        seeds = (
            self.scenario.seeds.world,
            self.scenario.seeds.events,
            self.scenario.seeds.sensor,
            self.scenario.seeds.controller,
        )
        digest = chain_start(self.scenario.hash(), seeds)
        for row in state_rows:
            if int(row["tick"]) == 0:
                continue
            digest = chain_next(digest, str(row["state_hash"]))
        return digest

    def _manifest(self, simulator: Simulator, digest: str) -> dict[str, Any]:
        assert self.scenario is not None
        controllers = {
            agent: {
                "id": self.controller_ids.get(agent, "fixed_roles"),
                "source": self.controller_sources.get(agent, "scripted"),
            }
            for agent in self.agents
        }
        return {
            "schema_version": SCHEMA_VERSION,
            "simulator_version": SIMULATOR_VERSION,
            "catalogue_version": CATALOGUE_VERSION,
            "reward_spec": REWARD_SPEC,
            "episode_id": f"{self.scenario.name}-{digest[:10]}",
            "scenario_name": self.scenario.name,
            "scenario_hash": self.scenario.hash(),
            "layout_id": self.scenario.layout,
            "seeds": self.scenario.seeds.model_dump(),
            "observation_level": self.scenario.observation_level,
            "horizon": self.scenario.horizon,
            "ticks": simulator.tick,
            "truncated": simulator.tick >= self.scenario.horizon,
            "controllers": controllers,
            "human_involved": self.human_involved,
            "backend": simulator.backend,
            "chain_digest": digest,
            "assumptions_note": ASSUMPTIONS_NOTE,
            "created_utc": datetime.now(UTC).isoformat(),
        }


def _box_rows(simulator: Simulator) -> list[dict[str, Any]]:
    rows = []
    for box in simulator.world.boxes:
        delivered = box.delivered_tick
        shipped = box.shipped_tick
        left = shipped if shipped >= 0 else delivered
        rows.append(
            {
                "box_id": box.id,
                "arrival_tick": box.arrival_tick,
                "final_status": box.status,
                "material": box.material,
                "processed": box.processed,
                "delivered_tick": delivered,
                "shipped_tick": shipped,
                "time_in_system": left - box.arrival_tick if left >= 0 else -1,
            }
        )
    return rows


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", "utf-8")


def _write_table(path: Path, schema: pa.Schema, rows: list[dict[str, Any]]) -> None:
    table = pa.Table.from_pylist(rows, schema=schema)
    pq.write_table(table, path)


__all__ = ["Recorder", "runs_directory"]
