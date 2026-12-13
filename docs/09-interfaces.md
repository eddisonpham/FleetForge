# 09. Interfaces

All public interfaces: the Python API, the privileged state vector, the PettingZoo environment, the CLI, the scenario file, and the server protocol. Signatures are described in prose; field names and values are exact.

## 1. Overview

| Interface | Used by |
| --- | --- |
| Python API (section 2) | Tests, scripts, other packages |
| Privileged state vector (section 3) | Recorder, replay, environment, viewer |
| PettingZoo environment (section 4) | Researchers and later learning code |
| CLI (section 5) | People and scripts |
| Scenario file (section 6) | People, presets, CLI, server |
| Server protocol (section 7) | The browser viewer and API clients |

## 2. Python API

- **load_scenario(name_or_path, overrides)**: loads a preset by name or a YAML file, merges overrides (section 6), validates, and returns an immutable resolved scenario with a hash. Raises `ScenarioError` with the failing field path and rule.
- **list_presets()**: returns the preset names, tiers and descriptions.
- **Simulator(scenario, backend="auto")**: the simulator facade. `backend` is `py`, `native` or `auto` (docs/15 section 10); every output is identical across backends.
  - `reset()` returns the initial observations and info for all agents. Uses the scenario's seeds.
  - `step(actions)`: `actions` maps agent id to action code. Returns a result with: observations per agent, masks per agent, rewards per agent (milli units), reward components per agent, executed actions and validity flags per agent, a `truncated` flag, and the list of event ids that started or ended at the new tick.
  - `observe(agent)` and `masks()`: current-tick observation and masks without stepping.
  - `privileged_state()`: the vector of section 3. `state_hash()`: the hex hash. `tick`: current tick. `events`: the full event table (scheduled and human).
  - `inject_event(type, target, duration, severity=None, agents=None)`: human injection (docs/06 section 5). Returns the event id or raises `InjectionError` with a reason.
  - `snapshot()` and `restore(snapshot)`: docs/07 section 4.
- **run_episode(scenario, controllers, recorder=None, human_provider=None)** (module `fleetforge.runner`): runs to the horizon with the given controllers and optionally records through the recorder object it is given. Returns the result summary and, if recording, the episode folder path.
- **read_episode(path)** and **validate_episode(path, deep=False)**: return table objects and a validation report (docs/07 section 6).
- **replay_exact(path)** and **replay_counterfactual(path, remove, mode)**: docs/07 sections 7 and 8.
- **controllers.registry**: `make_controller(id, agent_id, static_map, seed)`, `list_controllers()`.

Observation vectors are plain integer lists in the core API; they become int32 NumPy arrays only in the environment wrapper.

## 3. Privileged state vector

Integer vector, the same everywhere it appears (recorder, replay, environment `state()`, viewer frames). Since version 2 it carries explicit counts for every factory block, so a reader never has to guess the length. The default floor (two lines, two AMRs, one claw, no refiner, one spawn) is 70 entries.

| Block | Width |
| --- | --- |
| tick | 1 |
| counters in order: arrivals, admitted, rejected, delivered, dropped, grasp_failures, blocked_moves, invalid_actions, exit_supply, exit_transport, exit_transfer, combined, shipped | 13 |
| infeed count (flat queue) and six ids, padded with -1 | 1 + 6 |
| belt count, n | 1 |
| belts: speed, progress, five slots (7 each) | 7n |
| staging count and two ids | 1 + 2 |
| AMR count, m | 1 |
| AMRs: x, y, carrying, carrying_processed (4 each) | 4m |
| claw count, c | 1 |
| claws: phase, timer, held_box (3 each) | 3c |
| refiner count, r | 1 |
| refiners: state, box, timer (3 each) | 3r |
| spawn count, s | 1 |
| spawns: queue count, then two ids (3 each) | 3s |
| grasp-fail, payload-drop, AMR-unavailable, demand multiplier, sensor mask, active event count | 6 |
| van phase, timer, load | 3 |

`vector_length(belts, amrs, claws=1, processors=0, spawns=1)` in `world/privileged.py` computes the length. The frontend decoder reads the counts, so it accepts any floor without a hard-coded size. The vector is a derived view; the canonical state and the state hash are defined in docs/07 section 3.

## 4. PettingZoo environment

`FleetForgeParallelEnv` implements the PettingZoo parallel API (verify against the installed version's `parallel_api_test`).

| Item | Specification |
| --- | --- |
| Construction | From a scenario name or object plus optional overrides, an optional `observation_level` override, and an optional `backend` |
| possible_agents | amr_0 .. amr_{n-1}, then claw_0 .. claw_{c-1}, where n is the layout fleet size (2..6) and c the claw count (1..3) |
| Observation space per agent | Box of int32, shape (34,) for AMRs and (28,) for the claw, low -1, high 1,000,000 |
| Action space per agent | Discrete(7) for AMRs, Discrete(3) for the claw |
| reset(seed, options) | `seed`, if given, sets all four scenario seeds to it; `options` may carry `scenario_overrides`. Returns observations and infos |
| step(actions) | Returns observations, rewards (float, milli-reward divided by 1000), terminations (always false), truncations (true for every agent at the horizon), and infos. After truncation the active agent list is empty |
| infos | Per agent: `action_mask` (int8 array), `executed_action`, `action_valid`, `reward_components` (list of milli values), `events_started` and `events_ended` (event ids) |
| state() | The privileged vector as an int32 array; `state_space` is a Box whose length is `vector_length(...)` for the scenario layout |
| Rendering | None (`render_mode` is None). The viewer is the visualization |
| Seeding | Same scenario and seed gives identical rollouts |

The wrapper contains no rules. Rewards are converted to float only here; the core and the recordings keep integers.

## 5. CLI

Command name `fleetforge` (console script). Output is plain text, with a final line of the form `OK` or `FAIL: reason` for commands that check something.

| Command | Purpose |
| --- | --- |
| `fleetforge scenarios` | List presets: name, tier, one-line description |
| `fleetforge run --scenario NAME [options]` | Run and record one episode |
| `fleetforge validate EPISODE_DIR [--deep]` | Run validators; print each failure; exit 1 on failure |
| `fleetforge replay EPISODE_DIR` | Exact replay check; prints hash match result or the first mismatch |
| `fleetforge counterfactual EPISODE_DIR (--remove ID or --all) [--mode recorded or controller:ID]` | Counterfactual replay; prints a per-stage table; with `--all` writes labels.json |
| `fleetforge export EPISODE_DIR --format csv --out DIR` | Convert tables to CSV |
| `fleetforge bench [--ticks N] [--backend B]` | Throughput benchmark; prints ticks per second per backend (all available backends when none is given) |
| `fleetforge serve [--host H] [--port P] [--runs-dir DIR]` | Start the server and viewer |
| `fleetforge demo` | Run the nominal scenario with fixed_roles, record, deep-validate, print the summary |

Options for `run` and `demo`: `--backend py|native|auto`. Options for `run`: `--controllers ID` or `--controllers amr_0=ID,amr_1=ID,claw_0=ID`; `--level 0|1|2`; `--seed N` (sets all four seeds) and `--seed-world`, `--seed-events`, `--seed-sensor`, `--seed-controller`; `--horizon N`; `--out DIR`; `--no-record`.

Exit codes: 0 success; 1 validation or replay failure; 2 usage or scenario error (with a clear message). Unhandled exceptions print a short message and exit 3 unless `FLEETFORGE_DEBUG` is set.

## 6. Scenario file

YAML (or JSON) with these fields. Models are validated strictly: unknown fields are errors.

| Field | Type and default | Overridable |
| --- | --- | --- |
| schema_version | integer, 1 | no |
| name | string | no |
| description | string | no |
| tier | nominal, single, compound, shifted or recovery | no |
| layout | `default_workflow` (the only value) | no |
| horizon | integer 100..2000, default 600 | yes |
| arrival_permille | integer 0..1000, default 90 | yes |
| observation_level | 0, 1 or 2, default 1 | yes |
| seeds | world, events, sensor, controller integers (0 to 2^63-1), defaults 0, 1, 2, 3 | yes |
| disruptions.warmup | integer >= 0, default 30 | yes |
| disruptions.cooldown | integer >= 0, default 15 | yes |
| disruptions.max_concurrent | integer 1..3, default 2 | yes |
| disruptions.rates_ppm | the seven type names mapped to integers 0..1,000,000, default zeros | yes |
| disruptions.bands | optional per type: severity low and high, duration low and high, overriding docs/06 section 1 | yes |
| disruptions.scripted | list of scripted events (type, target, onset, duration, optional severity, optional agents) | yes |
| controllers | optional mapping agent id to controller id | yes |

Validation rules: scripted events satisfy eligibility and the same-target rule; bands have low at most high, durations at least 1, severities within the type's allowed range (probabilities 0..1000, speeds 0..1000, multiplier 1000..5000); every event onset is below the horizon; warmup is below the horizon. Failures raise `ScenarioError` with the field path.

Overrides are a nested mapping of the overridable fields. Overriding a non-overridable field is an error. The resolved scenario is saved as `scenario.yaml` in every episode.

Presets live in `scenarios/*.yaml`, one file per preset in docs/06 section 6, and are packaged with the wheel.

## 7. Server protocol

FastAPI application served by uvicorn on 127.0.0.1 by default. JSON everywhere. The server holds up to 8 sessions in memory and discards a session after 30 minutes idle. It serves the built frontend at `/`.

### 7.1 REST

| Method and path | Purpose |
| --- | --- |
| GET /api/scenarios | Presets: name, tier, description, hash |
| GET /api/scenarios/{name} | The resolved scenario as JSON, plus the static layout (grid size, cell types, special cells, obstacles) and the constants the viewer needs |
| POST /api/sessions | Body: scenario, overrides, controllers per agent (any registry id or `human`), observation level, seeds, `backend` (default `auto`), `human_wait` (default true), and optional `layout`: a built-in plant id or a layout document. Documents carry grid, cells (including shelf, obstacles, `infeed_picks`, `staging_picks` and `shelf_drops`), 2..4 `amr_starts`, belt paths, and `props` (pallet, bin, charger or barrier cells). Returns session_id, the hello payload, and the first frame |
| GET /api/sessions/{id} | Status: tick, running, speed, human-controlled agents |
| DELETE /api/sessions/{id} | Close |
| POST /api/sessions/{id}/save | Write the episode now (valid at any tick; truncates the record at that tick). Returns episode_id |
| GET /api/episodes?scenario=&sort=&limit= | Saved episodes from the SQLite index: id, scenario, seeds, ticks, admitted, combined, delivered, shipped, revenue, cost, profit, events, validation status. `sort` is `recent` (default), `profit`, `shipped` or `delivered`; `scenario` and `limit` filter |
| GET /api/examples | The nine example runs with their scenario, plant, seed, controllers, theme and measured profit, revenue, cost and shipments (D-057) |
| GET /api/episodes/{id} | Manifest, summary, events |
| GET /api/episodes/{id}/frames?from=A&to=B | Frames in the same shape as live frames, capped at 1000 per request |
| POST /api/episodes/{id}/validate | Body: `deep` flag; returns the validation report |
| POST /api/episodes/{id}/replay | Exact replay result |
| POST /api/episodes/{id}/counterfactual | Body: remove id, mode; returns the result of docs/07 section 8 |

Errors are JSON with `error` (a short code) and `detail`, with proper HTTP status codes (400 validation, 404 unknown id, 409 conflict, 422 schema).

### 7.2 WebSocket `/ws/sessions/{id}`

Server to client messages (each has a `type`):

| Type | Content |
| --- | --- |
| hello | Static layout, constants, scenario summary, agent list, per-agent controller ids, current speed |
| frame | `tick`, `state` (the privileged vector), `active_events` (ids), `events_new` (full records of events that started at this tick), `actions` (per agent: code, executed code, validity, source), `rewards` (per agent, milli units), `masks` (only for human-controlled agents), `done` |
| event_rejected | Reason for a rejected injection |
| ended | The episode reached the horizon; includes a save offer |
| error | Code and detail |

Client to server messages:

| Type | Content |
| --- | --- |
| play, pause | Start or stop the tick loop |
| step | Advance by one tick (only when paused) |
| set_speed | Ticks per second: one of 1, 2, 5, 10, 30 |
| take_control, release_control | Agent id; switches that agent to or from the human controller |
| human_action | Agent id and action code for the next tick |
| inject_event | Type, target, duration, optional severity and agents |
| reset | Optional seed overrides; starts a fresh episode in the same session |
| save | Same as the REST save |

Tick loop: at the session speed, if every human-controlled agent has a pending action the tick runs; otherwise, in `human_wait` mode, the session waits (and reports `waiting_for` in its status), and in the non-wait mode a missing human action is NOOP. A human action applies to exactly one tick. Human actions and injections are recorded with source `human`.

Concurrency: one asynchronous loop per session; commands are applied between ticks only.

### 7.3 Security and limits

Bind to 127.0.0.1 unless `--host` is given. No authentication in the MVP (documented). Request bodies are size-limited; episode ids are validated as folder names inside the runs directory (no path traversal).
