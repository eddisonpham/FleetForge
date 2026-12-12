# 07. Determinism, recording and replay

This file defines the keyed random function, canonical state hashing, snapshot and restore, the episode data format and its validators, and exact and counterfactual replay. It contains the numbers a test needs to prove conformance.

## 1. Determinism contract

With the same scenario, resolved seeds, controllers and action sequence, on the same simulator version, the core reproduces byte-identical state hashes on any supported platform and under any `PYTHONHASHSEED`. This is verified by double runs, snapshot-and-restore runs, and replay, as listed in docs/12.

Rules (also invariants D1 to D3 in CLAUDE.md): integer state only; no floats, sets, wall-clock time, global RNG or iteration over unordered containers in the core; every random choice is a keyed draw.

## 2. Keyed random function

`draw(master_seed, stream, keys...)` returns an unsigned 64-bit integer. It is a pure function. There is no generator state.

Algorithm (normative):
1. Build a byte string: the ASCII bytes `FFv1`; then the master seed as 8 bytes big-endian unsigned; then one byte holding the length of the stream name in UTF-8, followed by those bytes; then one byte holding the number of keys; then each key as 8 bytes big-endian signed.
2. Hash it with BLAKE2b using an 8-byte digest.
3. Interpret the digest as an unsigned big-endian integer.

`draw_mod(master_seed, stream, n, keys...)` is `draw(...)` modulo n.

### Conformance vectors (computed from the algorithm above)

| master_seed | stream | keys | draw (decimal) | modulo 1000 | modulo 1,000,000 |
| --- | --- | --- | --- | --- | --- |
| 0 | demand | (0) | 7101920856187890939 | 939 | 890939 |
| 0 | demand | (1) | 7228904484595205901 | 901 | 205901 |
| 1 | onset | (0, 599) | 4688951765387847177 | 177 | 847177 |
| 7 | grasp | (42, 1) | 6660489899131376751 | 751 | 376751 |
| 123456789 | sensor | (2, 33, 599) | 7686338332927859090 | 90 | 859090 |
| 18446744073709551615 | mark | (6, 30, 3) | 5086936659048938917 | 917 | 938917 |
| 5 | x | (-1) | 12509358973067569869 | 869 | 569869 |
| 0 | demand | () | 6326600761883150207 | 207 | 150207 |

### Streams and master seeds

| Master seed | Streams (keys) | Used by |
| --- | --- | --- |
| world | `demand` (tick), `grasp` (tick, 0 or 1) | docs/04 |
| events | `onset` (type index, tick), `mark` (type index, tick, field) | docs/06 |
| sensor | `sensor` (agent index, field index, tick) | docs/05 |
| controller | `ctrl` (agent index, tick) | the random_valid controller |

Seeds are four integers in the scenario: `world`, `events`, `sensor`, `controller`. All four are recorded.

## 3. Canonical state, hash and chain

- The **canonical state** is a dictionary of integers, lists and fixed-key dictionaries covering every simulation variable in docs/04. It excludes the observation history and the event schedule. Its exact schema (every implementation, in every language, must produce exactly this):

| Key | Value |
| --- | --- |
| `tick` | integer |
| `counters` | dictionary with the eleven counters of docs/04 section 4, keyed by their names |
| `infeed` | list of box ids in FIFO order (no padding) |
| `belts` | list in layout order, one dictionary per line: `slots` (one id or -1 per path cell), `progress`, `speed` |
| `claw` | dictionary: `phase`, `timer`, `held_box` |
| `staging` | list of box ids in FIFO order (no padding) |
| `amrs` | list of two dictionaries (amr_0 then amr_1): `x`, `y`, `carrying` |
| `boxes` | list of dictionaries sorted by `id`: `id`, `status`, `processed`, `arrival_tick`, `delivered_tick` |
| `overlays` | dictionary: `grasp_fail`, `payload_drop`, `amr_unavail`, `demand_mult`, `sensor_mask` (the values of docs/09 section 3 indices 47 to 51) |
| `active_events` | sorted list of active event ids |

- **State hash:** SHA-256, as lowercase hex, of the canonical state serialized as JSON with sorted keys (by code point), separators `,` and `:` with no whitespace, ASCII output, and integers in plain decimal. Python reference: `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)`. The native core (docs/15) must emit the same bytes.
- **Chain digest:** `h0` = SHA-256 of the scenario hash, a newline, and the four seeds as decimal text joined by commas. `h(t+1)` = SHA-256 of `h(t)` plus the state hash of tick t+1, both as text. The final digest summarizes the whole episode.
- **Scenario hash:** SHA-256 of the resolved scenario (all fields, defaults filled) serialized as canonical JSON, excluding `description`.

## 4. Snapshot and restore

A snapshot is a deep, self-contained copy of: the world state, the observation history (docs/05 section 4.4), the event schedule with human events, the tick, and the resolved seeds. Restoring it must make the simulator indistinguishable from the original: stepping both with the same actions yields identical state hashes and identical observations (T-WLD-3, T-OBS-7).

## 5. Episode folder

Written once at the end of an episode (an episode is held in memory while running). The folder is `runs/<episode_id>/`, written to a temporary name and renamed on success.

| File | Content |
| --- | --- |
| manifest.json | Versions and provenance (section 5.1) |
| scenario.yaml | The resolved scenario exactly as run |
| trajectory.parquet | Global state per tick (section 5.2) |
| agent_steps.parquet | Agent streams (section 5.3) |
| events.parquet | The event table (section 5.4) |
| boxes.parquet | One row per admitted box (section 5.5) |
| summary.json | Integer summary (section 5.6) |
| validation.json | The shallow validation report written at save time (a benchmark recording may skip that pass and record `"level": "skipped"`; the episode still validates on demand) |
| labels.json | Optional. Written by `counterfactual --all` (section 8) |

The runs folder also holds `.index.sqlite`, a derived SQLite index over the episode folders (D-049). It is not part of any episode: every row is rebuilt from `manifest.json`, `summary.json` and `validation.json`, so deleting it loses nothing. A folder whose manifest is unchanged is never re-read.

**Episode id:** the scenario name, a hyphen, and the first 10 hex characters of the final chain digest. It is content-addressed. If the folder exists with the same id, the content is identical by construction; skip the write.

### 5.1 manifest.json

Required keys: `schema_version` (1), `simulator_version`, `catalogue_version`, `reward_spec` (`r1`), `episode_id`, `scenario_name`, `scenario_hash`, `seeds` (four integers), `observation_level`, `horizon`, `ticks` (executed ticks), `truncated` (bool), `controllers` (per agent: controller id and action source), `human_involved` (bool), `backend` (`py` or `native`; excluded from every comparison, like `created_utc`), `chain_digest`, `assumptions_note` (the string "Event rates, severities and durations are synthetic design assumptions."), `created_utc` (written by the recorder; excluded from every comparison).

### 5.2 trajectory.parquet

One row per tick for ticks 0 to T inclusive. Row t is the state **after t ticks have run** and after any human injection for tick t has been applied. The recorder captures row t at the start of step t (and the final row after the last step).

| Column | Type | Meaning |
| --- | --- | --- |
| tick | int32 | t |
| state_hash | string | State hash |
| state | list of int32 | The privileged vector (docs/09 section 3), 54 entries on the default layout plus 7 per extra belt and 4 per extra AMR |
| active_events | list of int32 | Event ids active on tick t |

### 5.3 agent_steps.parquet

One row per (tick, agent) for ticks 0 to T-1.

| Column | Type | Meaning |
| --- | --- | --- |
| tick | int32 | t |
| agent | string | amr_0, amr_1, claw_0 |
| obs | list of int32 | Observation at the scenario's level, at tick t |
| mask | list of bool | Action mask at tick t |
| action | int8 | The action as supplied |
| action_valid | bool | The action was valid under the mask |
| action_executed | int8 | After sanitizing (NOOP if invalid or the agent was unavailable) |
| action_source | string | human, scripted, heuristic, random, or learned |
| controller_id | string | The controller's registry id (or `human`) |
| reward | int32 | Per-agent scalar in milli-reward units |
| reward_components | list of int32 | In order: delivered, rejected, dropped, queue, invalid_action |
| next_obs | list of int32 | Observation at tick t+1 |
| terminated | bool | Always false |
| truncated | bool | True on the last step |

### 5.4 events.parquet

One row per event (docs/06 section 3): event_id, type, family, target, target_index, onset, end, duration, severity, params, source, recovery. Sorted by onset, type index, target index, with human events after scheduled events at equal onset.

### 5.5 boxes.parquet

One row per box record: box_id, arrival_tick, final_status, material, processed, delivered_tick, shipped_tick, time_in_system (shipped_tick when shipped, else delivered_tick, minus arrival_tick, or -1). There is one row per admission and one per assembled product, so the row count is `admitted + combined` (D-044).

### 5.6 summary.json (all integers)

Final counters; `ticks`; `throughput_per_1000_ticks` (shipped * 1000 // ticks); `delivered_per_1000_ticks` (delivered * 1000 // ticks); `time_in_system_mean`, `time_in_system_median`, `time_in_system_p95` (over delivered boxes, nearest rank using integer arithmetic, 0 if none); `max_infeed_count`; `queue_mean_x1000` (sum of per-tick queue sizes * 1000 // ticks); `claw_busy_permille` (ticks with a claw phase other than IDLE, times 1000, divided by ticks); `events_total` and `events_by_type`; `degraded_ticks` (ticks with at least one active event); `reward_totals` per agent and per component; `products` (products made per recipe, one key per product in catalogue order) and `shipped_products` (of those, the ones the van took); `economics` (revenue, every cost line, `cost_total`, `profit`, `profit_per_1000_ticks`, docs/04 section 9.5); `chain_digest`.

## 6. Validators

Shallow validation runs at save time and from the CLI. Deep validation additionally replays. Every check has an id; each failure reports the id, the table, the row and the reason.

| Id | Check | Level |
| --- | --- | --- |
| V1 | All required files exist; manifest keys are present and versions are supported | shallow |
| V2 | Each table has exactly the documented columns and types | shallow |
| V3 | trajectory ticks are 0..T contiguous; agent_steps has 3 rows per tick 0..T-1; ids and agent names are valid | shallow |
| V4 | Vector lengths are exact (state derived from the layout, AMR obs 34, claw obs 28, masks 7, 7, 3, reward components 5) | shallow |
| V5 | Actions are within range; action_executed is NOOP when action_valid is false; the mask agrees with action_valid | shallow |
| V6 | The scalar reward equals the sum of its components, and component values are among those allowed in docs/05 | shallow |
| V7 | `truncated` is true exactly on the last step and `terminated` is never true; the last tick equals the manifest `ticks` | shallow |
| V8 | next_obs at step t equals obs at step t+1 for each agent | shallow |
| V9 | World invariants (docs/04 section 7) hold on every state vector (those expressible from the vector: conservation, containers, cell occupancy, counters monotone non-decreasing) | shallow |
| V10 | Every event references a valid type, target and eligible target; onset and end are within [0, horizon]; ids are unique; active_events in trajectory match the table | shallow |
| V11 | The chain digest recomputed from the recorded state hashes equals the manifest and summary values | shallow |
| V12 | No oracle leakage: at levels 1 and 2 the oracle slots are zero in every observation | shallow |
| V13 | The summary agrees with the tables | shallow |
| V14 | Exact replay (section 7) reproduces every state hash and observation | deep |
| V15 | The generator regenerates exactly the recorded `generator` and `scripted` events from the recorded scenario and seeds | deep |

## 7. Exact replay

Inputs: an episode folder. Procedure: load the resolved scenario and seeds; load the event table as the schedule (not the generator); create a simulator and feed it the recorded `action` column in order; compare every state hash and every observation against the recording. Success means all match. Human-involved episodes replay exactly because human actions and injected events are in the record. The replay result lists the first mismatching tick and field, if any.

## 8. Counterfactual replay

Inputs: an episode, one event id to remove (or `all`), and a mode.

| Mode | Behavior |
| --- | --- |
| recorded (default) | Re-run the recorded actions against the schedule without the event. Actions that become invalid are sanitized to NOOP by the normal rule |
| controller:<id> | Closed loop. Run two fresh episodes with the named controller for all agents, with the same scenario and seeds, one with the full recorded schedule (F) and one without the event (C) |

Result: the tick of first state divergence (none if the hash series are identical), exit series per stage for both runs, final counter differences, and the labels of docs/06 section 7. In recorded mode F is the original recording. Removing an event that only affects observations (sensor_dropout) leaves the state hash series identical (T-RPL-5).

`counterfactual --all --mode controller:greedy_nearest` computes labels for every event, saved as `labels.json`: a list of objects with the event id, the mode, the reference controller, and every label field in docs/06 section 7.

## 9. Golden traces

`tests/golden/` holds committed reference runs, each with the scenario name, seeds, controller, tick count, final chain digest, final counters, and the state hash every 100 ticks. They are created progressively: at step 07 for `nominal` with a fixed action script; at step 10 for `nominal` with each of fixed_roles, greedy_nearest, recovery_aware and random_valid; at step 11 for all ten presets with fixed_roles. Creating a golden is not an update; changing an existing one is. Golden traces are regenerated only through a documented command and only with a decision entry stating the reason. They guard against accidental behavior change and are the contract any other implementation must reproduce: the native core (docs/15) must match every golden trace, and goldens are always produced by the Python reference.

## 10. Version stamping

`simulator_version`, `catalogue_version` and `schema_version` are written in every manifest and every golden trace. Readers refuse unknown major versions with a clear message.
