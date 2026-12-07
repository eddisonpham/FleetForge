# FleetForge

A deterministic material-handling simulator: a fleet of mobile robots, a ten-cell two-line conveyor and a claw
station feeding a four-stage line, with seeded disruptions, bit-exact recording and replay,
a PettingZoo API, a CLI, and an isometric browser control deck with human driving.

## Quick start

```bash
uv sync --all-extras
uv run fleetforge demo
uv run fleetforge serve
```

Open <http://127.0.0.1:8000>, open **Example runs**, pick a run and press **Play**.

`fleetforge demo` runs the nominal scenario, records it, deep-validates the episode and prints
the summary. `fleetforge serve` starts the API and the viewer on localhost.

Requirements: Python 3.11+ and [uv](https://docs.astral.sh/uv/). Node 20+ is only needed to
rebuild the viewer (`make frontend`); a prebuilt copy ships in the repository.

## Commands

| Command | What it does |
| --- | --- |
| `fleetforge scenarios` | List the ten scenario presets |
| `fleetforge run -s nominal --seed 7` | Run and record an episode into `runs/` |
| `fleetforge validate runs/<id>` | Check an episode against validators V1–V13 |
| `fleetforge validate runs/<id> --deep` | Add replay checks V14–V15 |
| `fleetforge replay runs/<id>` | Bit-exact action replay |
| `fleetforge counterfactual runs/<id> --all` | Labels for every event, written to `labels.json` |
| `fleetforge export runs/<id> --out export/` | Convert the Parquet tables to CSV |
| `fleetforge bench` | Measure simulator throughput |
| `fleetforge demo` | Nominal run, record, deep-validate |
| `fleetforge serve` | API + viewer on `127.0.0.1:8000` |

Exit codes: `0` success, `1` validation or replay failure, `2` usage or scenario error,
`3` internal error. Every success line prints `OK`, every failure line starts with `FAIL:`.

## Python API

```python
import fleetforge

scenario = fleetforge.load_scenario("nominal", {"seeds": {"world": 7}})
result = fleetforge.run_episode(scenario, "fixed_roles", recorder=None)
print(result.ticks, result.counters["delivered"])

env = fleetforge.FleetForgeParallelEnv("nominal")
observations, infos = env.reset(seed=0)
```

Agents are `amr_0`, `amr_1` and `claw_0`. AMR actions are `NOOP, UP, DOWN, LEFT, RIGHT, PICK,
DROP`; claw actions are `NOOP, PICK, RELEASE`. Agents only ever see the observation vector and
their own action mask; ground truth stays in the privileged channel.

## Episodes

Each run writes `runs/<scenario>-<digest>/`:

| File | Contents |
| --- | --- |
| `manifest.json` | Versions, seeds, controllers, horizon, chain digest, backend |
| `scenario.yaml` | The fully resolved scenario that was simulated |
| `trajectory.parquet` | Tick, state hash, 53-entry privileged state, active events |
| `agent_steps.parquet` | Observation, mask, action, validity, executed action, reward |
| `events.parquet` | Every disruption with onset, duration, severity and source |
| `boxes.parquet` | One row per box: arrival, final status, delivered tick |
| `summary.json` | Counters, exits and totals |
| `validation.json` | Validator results |

Two runs with the same scenario, seeds and actions produce identical state hashes and the same
chain digest. `fleetforge replay` proves it per episode; `tests/golden/` holds committed traces.

## Viewer

The viewer is a clean light control room around an isometric Three.js floor. **Example runs**
opens a side panel with nine sessions from nominal to severe. Each run simulates its own plant
layout: an L, a zigzag, a doubled-back dual line, a U-shaped loop, a compact corner, a wide run, a
serpentine, a long dock and a switchback, each with two conveyor lines that turn a corner, its own
station placement, placed objects and four to six AMRs. Floors carry pallets, bins, charging posts
and safety barriers that robots route around, in the example plants and in the builder.
Scenario, seed, controllers, speed, conveyor construction (slat, roller, trough, panel), infeed
(pallet, hopper, cart), storage (pallet, rack, bin), floor treatment and plant orientation, the site
(yard, harbour, workshop, loading dock, rail spur or depot), and the AMR and claw design change too. A seven-page quick-start guide opens on first visit and any time from **Guide**.

**Floor builder** opens a 20x12 grid where you paint both conveyor paths (straight or turning), the
seven station cells, shelf cells, obstacles and two to six AMR starts. The floor is validated as you
paint, and **Start session on this floor** runs it like any other session: the episode records the
layout document, so it replays and verifies bit-exactly later.

The floor shows the belts, the claw gantry, every AMR and every box by status. Panels cover
run controls, session setup, agents, metrics, the event log and disruption injection; Replay
adds a scrubber, bit-exact verification and counterfactual labels.

Controls: **Play / Pause / Step**, speed 1–30 ticks/s, select an agent card to control it, then
`WASD`/arrows, `E` pick, `R` drop or release, `Space` wait, `Tab` to cycle controlled agents.
Seed, observation level and per-agent controllers live under **Advanced**. Hidden faults
appear only when **Show hidden faults** is ticked.

## Development

```bash
make check          # ruff + format check + mypy
make test-fast      # Python unit and integration tests
make frontend-test  # viewer unit tests and typecheck
make e2e            # browser smoke test (skips without Chromium)
make bench          # throughput numbers
make frontend       # rebuild the viewer into the package
```

Measured on the development host (Windows 11, Python 3.13): about **6,900 ticks/s** without
recording for a 600-tick nominal episode (5,311 before the step 29 layout cache) and **2,742
ticks/s** with Parquet recording.

## Limitations

- Release 0.1 runs 2 to 6 AMRs and one claw; the example runs use 4 to 6. A second claw would need a second conveyor hand-off (backlog B-004); belt lines are capped at two, at most five cells each, and AMRs above the first two share the takeaway role under fixed roles.
- The native C++20 core is not built. The backend is `py`; `--backend native` reports that the
  module is unavailable instead of pretending. See `work/DECISIONS.md` (D-011).
- Linux is the supported deployment target in the specifications; this build was developed and
  verified on Windows 11 through Git Bash.
- No scenario authoring beyond the floor builder, no learning stack, no experiment grid (see `work/BACKLOG.md`).

## Documents

`docs/01`–`docs/15` are the specifications this build follows, `CLAUDE.md` is the operating
manual, and `work/` holds the status ledger, decisions, backlog and step reports.

MIT licensed.
