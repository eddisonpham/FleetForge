# 12. Tests and acceptance

Every test ID referenced in docs/11 is defined here. Write each test before or with the code it covers (invariant E1). Never weaken a test to make it pass (E2).

## 1. Principles

- Layout: `tests/unit` (one file per module), `tests/contract` (entity and interaction rules on hand-built worlds), `tests/integration` (runner, recording, replay, environment, CLI, server), `tests/golden` (committed traces), `tests/e2e` (browser).
- Markers: `slow` (more than 5 seconds), `e2e`. `make test-fast` excludes both. A per-test timeout of 60 seconds applies.
- Contract tests build worlds with `tests/helpers.py` from compact descriptions, step the real rules, and assert exact tick numbers and state. Do not mock the core (E4).
- Property tests (hypothesis) generate random valid action sequences and assert invariants. Pin their seeds with `derandomize` so failures are reproducible.
- A new contract test must be shown to fail against a deliberately broken rule before it is trusted (the sabotage check in skill `ff-validate-step`).

## 2. Test catalogue

### Foundation (steps 00 to 03)
| ID | Proves |
| --- | --- |
| T-ARCH-1 | Import layering of docs/03: no module imports from a layer it may not; controllers never import world or dynamics |
| T-ENV-0 | The package imports; version strings are present and semantic |
| T-SCN-1 | Every preset loads, validates, and has the tier, rates and level listed in docs/06 section 6 |
| T-SCN-2 | At least 15 invalid scenarios are rejected with the right field path: unknown field, non-overridable override, horizon out of range, bad probability, scripted event with ineligible target, overlapping scripted events on one target, onset beyond horizon, band with low above high, and so on |
| T-SCN-3 | The scenario hash is stable across key order and ignores `description`; it changes with any other field |
| T-CAT-1 | The catalogue lists the seven event types with indices and eligible targets exactly as in docs/06 and the layout cells exactly as in docs/04 |
| T-RNG-1 | The eight conformance vectors of docs/07 section 2, as `draw` and both moduli |
| T-RNG-2 | Keyed independence: a draw does not depend on any other draw having happened; different streams, seeds and keys differ |
| T-RNG-3 | The distribution of `draw` modulo 1000 over 100,000 keys has every bucket within 30% of expected |
| T-WLD-1 | The initial world matches docs/04 section 2 exactly (positions, empties, counters, overlays) |
| T-WLD-2 | The state hash is stable across processes and PYTHONHASHSEED values; any change to any single state field changes the hash |
| T-WLD-3 | Snapshot and restore round-trips; mutating the original after a snapshot does not alter the snapshot |
| T-WLD-4 | The invariant checker detects each planted violation (duplicate box id, box in two containers, AMRs sharing a cell, inconsistent claw, negative counter, broken conservation) |

### Rules (steps 04 to 07)
| ID | Proves |
| --- | --- |
| T-DEM-1 | Arrival frequency over 100 seeds is within 4 standard deviations of the expected rate; surge multiplier scales it; probability is capped at 1000 |
| T-DEM-2 | A full infeed rejects arrivals, counts them, and assigns no box id |
| T-BLT-1 | At speed 1000 a lone box advances one slot every 2 ticks; a full contiguous train moves together |
| T-BLT-2 | At speed 0 nothing advances and progress does not carry over into a burst when speed returns |
| T-BLT-3 | A box leaves belt A slot 4 for belt B slot 0 only when that slot is empty; belt B is updated first |
| T-BLT-4 | A box in belt B slot 4 stays until taken |
| T-BLT-5 | At speed 500 a box advances one slot every 4 ticks; speeds between 0 and 1000 accumulate progress exactly |
| T-CLW-1 | Acquire timing: PICK at tick t gives HOLDING at t+2 and removes the box from belt B slot 4 at t+2 |
| T-CLW-2 | Transfer timing: RELEASE at t+3 gives RELEASING at t+6 and staging append plus IDLE at t+7 |
| T-CLW-3 | With the grasp-failure overlay at 1000 every acquire fails, the box stays, `grasp_failures` counts; at 0 none fails; the draw is keyed (stream `grasp`, keys (tick, 0)) |
| T-CLW-4 | With the drop overlay at 1000 every release drops the box; staging stays unchanged; the draw uses keys (tick, 1) |
| T-CLW-5 | A full staging makes RELEASING wait without consuming a draw; it completes when space appears |
| T-CLW-6 | Claw masks are exactly as in docs/05 in every phase |
| T-AMR-1 | Moves: valid moves change position; blocked moves (obstacle, boundary, other AMR) leave position and count `blocked_moves` |
| T-AMR-2 | Pick rules: infeed and staging picks take the front box; no pick when carrying, when away from a pick cell, or when empty |
| T-AMR-3 | Drop rules: unprocessed box onto an empty belt A slot 0 at the load cell; processed box to the shelf at the drop cell; every other combination is invalid |
| T-AMR-4 | Sequential resolution: two AMRs targeting one cell, the lower id wins and the other counts a blocked move; an AMR may enter the cell another just vacated |
| T-AMR-5 | An unavailable AMR does nothing, stays put, occupies its cell, and incurs no invalid-action penalty |
| T-TCK-1 | A scripted sequence takes one box through every status to DELIVERED, with the box statuses and counters at each step asserted |
| T-TCK-2 | Property: with random valid actions for 200 hypothesis cases and 600 ticks each, all world invariants hold after every step |
| T-TCK-3 | Tick order: each of the nine steps of docs/04 section 6 is individually demonstrated (for example the claw acts before AMRs, belt B before belt A, masks use start-of-tick state) |
| T-TCK-4 | Determinism: two runs with identical inputs give identical hash series; a run interrupted by snapshot and restore gives the same series; PYTHONHASHSEED variation gives the same series |
| T-TCK-5 | Truncation at the horizon; `terminated` is never true; stepping after truncation raises a clear error |
| T-MSK-1 | Masks for every agent in a table of situations match docs/05 section 3 |
| T-MSK-2 | An invalid action becomes NOOP, increments `invalid_actions`, applies the agent's -10 component, and leaves the world as if NOOP |
| T-MSK-3 | Masks do not change when an event is active (the same world with and without any overlay gives equal masks); an unavailable AMR's mask is unchanged |
| T-RWD-1 | Each reward component fires exactly as in docs/05 section 5; scalars are sums of components; team parts are shared |
| T-GLD-1 | The golden traces for the current step's list reproduce exactly; the generator command is documented in `tests/golden/README.md` |

### Observation and disruptions (steps 08, 09)
| ID | Proves |
| --- | --- |
| T-OBS-1 | Layout tables give lengths 34, 34 and 28; every field's value is correct on hand-built worlds at level 1 |
| T-OBS-2 | At levels 1 and 2 all oracle slots are zero; at level 0 flags and severities equal the active events; `own_unavailable` follows the AMR overlay at every level |
| T-OBS-3 | No leakage: perturbing every world field outside the layout never changes level 1 or 2 observations |
| T-OBS-4 | Level 2 remote fields equal the value from tick t-3 (initial world for t below 3); local fields are current |
| T-OBS-5 | Level 2 missing rate across 200 episodes of fields is within 30% of 100 permille; missing values are -1; the draw is keyed (stream `sensor`, keys (agent index, field index, tick)) |
| T-OBS-6 | Sensor dropout sets exactly that agent's remote fields to -1 at levels 1 and 2 and does nothing at level 0; local fields are unaffected |
| T-OBS-7 | Snapshot and restore preserve the history: observations after restore match the original run at level 2 |
| T-DIS-1 | The schedule is identical for equal scenario and seeds, and differs for different event seeds |
| T-DIS-2 | Over 200 seeds of the compound and shifted presets: eligibility, same-target no-overlap, cooldown, `max_concurrent`, the AMR rule, warmup and horizon clipping all hold |
| T-DIS-3 | Each of the seven types produces exactly the overlay and world effect of docs/06 section 2 |
| T-DIS-4 | Human injection: immediate effect on observation, event recorded with source human and id 10000, rejection with a reason for each failing rule, no state change on rejection |
| T-DIS-5 | Scripted events appear with source scripted; the `recovery_scripted` event table matches docs/06 exactly |
| T-DIS-6 | The schedule does not depend on controllers, actions or world state |
| T-DIS-7 | Tier properties: nominal has no events; single presets only contain their own types; compound presets contain at least two types across seeds 0..9; at least one event in at least 8 of 10 seeds for each generated preset |
| T-DIS-8 | Event ids are assigned in the order of docs/06 section 4 |

### Controllers, recording, replay (steps 10 to 12)
| ID | Proves |
| --- | --- |
| T-CTL-1 | For every controller, preset (three seeds each) and level, every returned action is true in the mask over whole episodes |
| T-CTL-2 | Controllers are deterministic; `random_valid` depends only on its keyed draws |
| T-CTL-3 | Distance fields equal an independent brute-force computation in the test; the next-move rule order is UP, DOWN, LEFT, RIGHT |
| T-CTL-4 | Scripted unit scenarios for each role of fixed_roles, greedy_nearest and recovery_aware (pick, carry, drop, wait on a blocked move, missing-value memory) |
| T-CTL-5 | The quality bar of docs/08 section 4 (marked slow) |
| T-CTL-6 | The human controller returns the pending action or NOOP, and never reads the world |
| T-CTL-7 | Liveness on every built-in plant for every navigating controller (`dispatch`, `fixed_roles`, `greedy_nearest`, `recovery_aware`): at least one box per twenty ticks over 300 ticks, no AMR waits 120 ticks while carrying, deterministic repeat runs, and goal cells come from the layout, not from constants |
| T-CTL-8 | Allocation on every built-in plant: every post belongs to one robot at most, every post cell is reachable, a plant never runs a crew with more than two robots and no post, every post owner is busy for at least a tenth of 300 ticks, the crew works every post but one, and both offload pads of a two-pad plant are stood on (`tests/integration/test_liveness.py`, `tests/unit/test_allocation.py`) |
| T-REC-1 | An episode folder has exactly the files of docs/07 section 5, with the documented columns and types, and the right row counts |
| T-REC-2 | Round trip: read_episode returns what was recorded, for every preset |
| T-REC-3 | The summary agrees with the tables and with an independent recomputation |
| T-REC-4 | Human actions and human events are recorded with source and controller id `human` |
| T-REC-5 | The episode id is content-addressed; re-recording the same run yields the same id and identical files except `created_utc` |
| T-VAL-1 | Validators V1 to V13 pass on clean episodes of every preset |
| T-VAL-2 | Planted corruptions are caught by the expected id: missing file (V1), wrong column or dtype (V2), skipped tick (V3), short vector (V4), valid flag flipped (V5), reward altered (V6), truncation flag wrong (V7), next_obs mismatch (V8), state vector made inconsistent (V9), event with bad target (V10), hash edited (V11), oracle value at level 1 (V12), summary altered (V13) |
| T-RPL-1 | Exact replay matches every hash and observation for all presets and all controllers |
| T-RPL-2 | Exact replay of a human-involved episode with injected events matches |
| T-RPL-3 | Counterfactual states equal the original up to the removed event's onset |
| T-RPL-4 | A scripted belt_jam on a steadily fed line gives a positive deficit in at least one stage at or after the root stage, and a cascade depth of at least 1 |
| T-RPL-5 | Removing a sensor_dropout event leaves the state hash series identical in recorded mode |
| T-RPL-6 | Label computation on synthetic exit series gives the documented values for stage_deficit, latency, affected_stages, cascade_depth and time_to_first_symptom, including the no-root-stage case |
| T-RPL-7 | V15 passes on generated episodes and fails when an event row is altered |

### Interfaces (steps 13 to 15)
| ID | Proves |
| --- | --- |
| T-ENV-1 | The installed PettingZoo parallel API test passes |
| T-ENV-2 | `action_mask` in infos equals the simulator masks every step; executed actions and validity are reported |
| T-ENV-3 | `state()` equals the simulator's privileged vector; spaces have the documented shapes and dtypes |
| T-ENV-4 | Same seed gives identical rollouts; different seeds differ; `options` overrides apply |
| T-CLI-1 | Each command on valid input exits 0 and prints the expected markers |
| T-CLI-2 | Usage and scenario errors exit 2 with a readable message; validation failure exits 1 |
| T-CLI-3 | Export writes a CSV per table with the same row counts |
| T-CLI-4 | `demo` records, deep-validates, and prints `OK` |
| T-SRV-1 | `/api/scenarios` and `/api/scenarios/{name}` return the documented payloads |
| T-SRV-2 | Session creation returns hello and the first frame with a state of the layout's documented length (54 on the default layout) |
| T-SRV-3 | WebSocket: play, pause, step, set_speed and reset behave as documented (use a high speed and a bounded number of frames) |
| T-SRV-4 | Human control: take_control, wait mode stalls until human_action arrives, then ticks once; release_control returns the agent to its controller |
| T-SRV-5 | inject_event accepted and rejected paths; event_rejected carries the reason; `events_new` appears in the next frame |
| T-SRV-6 | Save, episode list, frames chunking (cap 1000), validate, replay and counterfactual endpoints |
| T-SRV-7 | Error codes, path traversal rejected, session limit enforced, sessions discarded when closed |
| T-UI-1 | The state decoder maps every documented field, including every belt block |
| T-UI-2 | Layout and isometric projection functions return expected screen positions for known cells |
| T-UI-3 | Keyboard mapping yields the documented action codes for AMRs and the claw and ignores unmapped keys |
| T-UI-4 | Protocol message builders and the frame parser round-trip the documented shapes |
| T-UI-5 | Event timeline geometry and the active-event selection logic |
| T-E2E-1 | Browser smoke test: load the page, start a session with fixed_roles, play, see the tick advance past 10, inject a belt jam, see it in the event log, take a screenshot with a non-blank canvas |

### Native core (steps 16 to 21)

All native tests carry the pytest marker `native` (Python side) or run in the C++ runner (`make native-test`). From step 18, the rules, observation, disruption, replay, environment and server tests listed in the sections above also run against the native backend through a `backend` fixture.

| ID | Contract |
| --- | --- |
| T-NAT-1 | The compiled module imports; `versions()` equals `version.py`; a version mismatch makes the module unavailable with a reason; the native build is warning-free under `-Wall -Wextra -Wpedantic -Werror` |
| T-NAT-2 | C++ `draw` equals the eight vectors of docs/07 section 2 and equals Python for 10,000 random (seed, stream, keys) combinations, including negative keys and the maximum seed |
| T-NAT-3 | BLAKE2b with an 8-byte digest and SHA-256 equal `hashlib` for 1,000 random inputs of lengths 0 to 300 and for the empty and 1,000,000-byte inputs |
| T-NAT-4 | For at least 50 worlds from random Python rollouts: loading the canonical dictionary into the native engine and asking for the canonical bytes returns exactly the Python bytes, and the hash equals Python's |
| T-NAT-5 | Native snapshot and restore round-trips; mutating the original after a snapshot does not alter the snapshot; a restored engine continues with identical state hashes |
| T-NAT-6 | Every rules contract test (T-DEM, T-BLT, T-CLW, T-AMR, T-TCK, T-MSK, T-RWD) passes on the native engine with the same assertions |
| T-NAT-7 | Golden traces reproduce on the native engine (step 18: the scripted-action golden; step 20: all of them) |
| T-NAT-8 | Over 100 seeds at each observation level with random valid actions for 600 ticks: observations, masks, rewards, components, executed actions and validity flags equal Python's at every tick |
| T-NAT-9 | Generated event tables equal Python's for every preset over 50 seeds; human injection returns the same ids and the same rejection reasons for every rejection case in T-DIS-4 |
| T-NAT-10 | Cross-backend sweep: every preset with every controller at level 1 and seed 0, plus levels 0 and 2 on three presets and three seeds, 600 ticks each: identical state hash series, chain digest, observations and rewards. Marked `slow` |
| T-NAT-11 | An episode recorded with one backend validates deeply and replays exactly on the other; the same inputs on both backends produce the same episode id and identical tables (ignoring `manifest.backend` and `created_utc`); a counterfactual gives the same result on both |
| T-NAT-12 | Under address and undefined-behavior sanitizers the C++ unit tests, the C smoke program and a 600-tick episode of every preset produce no report |
| T-NAT-13 | The C smoke program, compiled as C11 against only `fleetforge_c.h`, creates an engine, runs 600 ticks of `nominal`, checks the final state hash against the golden value, exercises error codes (bad config, bad argument, small buffer, rejected injection) and destroys the handle without leaks |
| T-NAT-14 | With `FLEETFORGE_BACKEND=py`, and with the module hidden, `make test-fast` passes; requesting `native` while unavailable raises `BackendUnavailable` with the reason; `auto` falls back to py; precedence is argument, then environment variable, then `auto` |
| T-NAT-15 | Native determinism: a double run gives identical hash series; a snapshot at tick 300 restored into a fresh engine continues identically (levels 1 and 2 once observations exist) |
| T-NAT-16 | Native input robustness (200 hypothesis cases): wrong-length actions, out-of-range actions, malformed config and out-of-range injection parameters raise the documented Python exceptions and never crash the process |
| T-NAT-17 | The PettingZoo parallel API test passes with `backend="native"`; a server session created with `backend: native` streams frames whose state vectors equal those of a py session with the same inputs |
| T-NAT-18 | The static audit finds none of the forbidden constructs of docs/15 section 7 in `native/src` and `native/include`, and flags each planted defect in its self-test |
| T-NAT-19 | The native initial world's canonical bytes and hash equal Python's for every preset |

## 3. Regression set

At every gate, after the step's own tests, run:
1. `make check`
2. `make test-fast` (all earlier steps' tests)
3. The golden trace test (T-GLD-1) once it exists
4. The double-run determinism test (T-TCK-4) from step 07 onward
5. From step 18 onward: `make native-test` and the cross-backend checks that exist so far (T-NAT-4, T-NAT-6, T-NAT-7; from step 20 also T-NAT-10)

Failures in an earlier step's tests are a regression and must be fixed before the step can pass.

## 4. Evidence rules

- Quote the command and the real result line (counts, durations) in the step report.
- When a gate has numerical bars (bench, quality bar), quote the measured numbers.
- Never write "tests pass" without having run them in this session.

## 5. Performance gates

| ID | Gate |
| --- | --- |
| T-PRF-1 | `make bench`: at least 1,500 ticks per second (nominal, fixed_roles, level 1, no recording) on the build machine; at least 400 ticks per second with recording. Floors may be lowered only as stated in docs/11 step 14 |
| T-PRF-3 | Native engine only (nominal, level 1 observations built every tick, a fixed scripted action sequence, no recording, no Python controller in the loop): at least 100,000 ticks per second on the build machine. The floor may be lowered with a decision entry, but not below 30,000 |
| T-PRF-4 | End to end through the facade with the `fixed_roles` controller at level 1 and no recording: the native backend is at least 2 times faster than the Python backend measured in the same run, and at least 3,000 ticks per second. Reported with a breakdown of time in the engine versus the controller |
| T-PRF-2 | A full 600-tick episode with recording and shallow validation completes in under 10 seconds; deep validation in under 20 seconds |

Record the machine description and the measured numbers in the report.

## 6. Final acceptance checklist (step 22)

All items need evidence in `work/reports/step-16.md`.

| Id | Item |
| --- | --- |
| A1 | A clean clone passes `make all` |
| A2 | Journeys J1 to J6 of docs/01 section 4 were executed and each succeeded; show the commands or API calls used |
| A3 | The built wheel installs in a clean environment; `fleetforge demo` and `fleetforge serve` work from it with the frontend served |
| A4 | Every test ID in this file exists and passes (list any marked skipped with the reason) |
| A5 | Golden traces reproduce; the double-run and PYTHONHASHSEED checks pass |
| A6 | A grep for the scope-fence terms of docs/01 section 3 finds nothing in `src/` or `frontend/src/` |
| A7 | No float arithmetic, set iteration, wall-clock or global RNG in the core packages (the determinism audit of skill `ff-determinism-guard` reports clean) |
| A8 | `README.md` documents install, three-command quick start, journeys, scenarios, limits and links to the specs |
| A9 | `work/STATUS.md`, `DECISIONS.md` and `BACKLOG.md` are current; every TODO in code has a backlog id |
| A10 | The final report in the CLAUDE.md format is written, including known limitations and the top backlog items |
| A11 | Journey J7 was executed where a toolchain exists: `make native`, native bench, and the demo chain digest equal on both backends |
| A12 | The equivalence sweep (T-NAT-10), the sanitizer run (T-NAT-12) and the C smoke test (T-NAT-13) pass |
| A13 | The full Python suite passes with `FLEETFORGE_BACKEND=py` and with `FLEETFORGE_BACKEND=native`; the pure-Python install path works without a compiler |
