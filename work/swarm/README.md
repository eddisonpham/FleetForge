# FleetForge black-box swarm

Nine independent test agents plus a master planner. The agents drive the product
from outside only:

- the installed `fleetforge` console command,
- a real HTTP and WebSocket server started by each agent,
- the built viewer in Chromium through Playwright,
- the documented Python API (`fleetforge.scenario`, `fleetforge.sim`,
  `fleetforge.recording`, `fleetforge.replay`, `fleetforge.envs`).

No agent imports world, dynamics, observation or server internals, and no agent
shares a server with another case, so a stuck session cannot fail the next test.

## Run

```bash
uv run python work/swarm/master.py                 # all agents, parallel
uv run python work/swarm/master.py --only backend_api,frontend_ui
uv run python work/swarm/master.py --timeout 900   # seconds per agent
```

Exit code 0 means every planned case ran and passed. A missing result file, a
case count that differs from the plan, a duplicate case id or an empty stage is
reported as a coverage problem and fails the run even when all returned cases
passed.

## Plan

| Agent | Cases | Domain |
| --- | ---: | --- |
| backend_core | 13 | Public API: lifecycle, determinism, snapshots, injection, backends |
| backend_cli | 15 | Every console command, exit codes, CSV export, all ten presets |
| backend_api | 13 | Health, scenarios, sessions, layouts, episodes, pagination, errors |
| backend_ws | 12 | Tick loop, speed, human wait, control, injection, reset, save, end |
| backend_record | 11 | Artifacts, schema versions, validators, tampering, counterfactuals |
| backend_env | 8 | PettingZoo parallel test, spaces, masks, rewards, state, seeding |
| frontend_ui | 19 | Guide, examples, live run, seven faults, human control, save, replay |
| frontend_builder | 9 | Tools, grid, validation, second supply lane, run a built floor |
| frontend_resilience | 7 | Viewports, bundle, routes, version leak, dead server, reload |

Stages covered: scenario, world, dynamics, observation, controllers,
disruptions, recording, replay, cli, api, env, viewer, builder, native.

## Artifacts

- `report.md` — plan, per-agent and per-stage tables, failures, every case.
- `results.json` — machine-readable rows (`id`, `stage`, `status`, `detail`, `ms`).
- `.artifacts/<agent>.log` and `.artifacts/<agent>.json` — raw evidence, ignored by git.

## Reading a failure

1. Open the agent log; the traceback names the case function.
2. Reproduce alone: `uv run python work/swarm/agents/<agent>.py --out /tmp/out.json`.
3. For browser cases, add a temporary probe under `.artifacts/` and print the real
   DOM values before changing an assertion. Two of the first 50 failures were
   product bugs, not test bugs: the sensor-dropout agent count and
   `native_available` claiming a backend that refuses to run.
