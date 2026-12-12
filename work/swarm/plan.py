"""The master plan: which black-box agents run, what they own, what they cover."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentPlan:
    slug: str
    domain: str
    role: str
    cases: int
    stages: tuple[str, ...]


STAGES: tuple[str, ...] = (
    "scenario",
    "world",
    "dynamics",
    "observation",
    "controllers",
    "disruptions",
    "recording",
    "replay",
    "cli",
    "api",
    "env",
    "viewer",
    "builder",
    "native",
)

AGENTS: tuple[AgentPlan, ...] = (
    AgentPlan(
        "backend_core",
        "Public Python API",
        "Scenario loading, simulator lifecycle, determinism, snapshots, injection, backends",
        13,
        ("scenario", "world", "dynamics", "observation", "disruptions"),
    ),
    AgentPlan(
        "backend_cli",
        "CLI",
        "Every console command, exit codes and CSV export through the real command line",
        15,
        ("cli", "scenario", "recording", "replay", "native"),
    ),
    AgentPlan(
        "backend_api",
        "REST API",
        "Health, scenarios, sessions, layouts, episodes, pagination and error codes",
        13,
        ("api", "scenario", "recording", "replay"),
    ),
    AgentPlan(
        "backend_ws",
        "WebSocket protocol",
        "Tick loop, speed, human waiting, control, injection, reset, save, end of shift",
        12,
        ("api", "controllers", "disruptions", "recording"),
    ),
    AgentPlan(
        "backend_record",
        "Recording and replay",
        "Artifacts, schema versions, validators, tampering, counterfactuals, determinism",
        11,
        ("recording", "replay", "world"),
    ),
    AgentPlan(
        "backend_env",
        "PettingZoo environment",
        "Parallel API test, spaces, masks, rewards, truncation, state vector, seeding",
        8,
        ("env", "observation", "controllers"),
    ),
    AgentPlan(
        "frontend_ui",
        "Viewer, as a user",
        "Tutorial, examples, live run, all seven faults, human control, save, replay",
        19,
        ("viewer", "controllers", "disruptions", "recording", "replay"),
    ),
    AgentPlan(
        "frontend_builder",
        "Floor builder, as a user",
        "Tools, grid painting, validation, second supply lane, run a hand-built floor",
        9,
        ("builder", "viewer"),
    ),
    AgentPlan(
        "frontend_resilience",
        "Viewer resilience",
        "Viewports, static assets, routes, version leaks, dead server behaviour",
        7,
        ("viewer", "api"),
    ),
)


def planned_cases() -> int:
    return sum(agent.cases for agent in AGENTS)


__all__ = ["AGENTS", "STAGES", "AgentPlan", "planned_cases"]
