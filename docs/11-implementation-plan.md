# 11. Implementation plan

Twenty-three steps (00 to 22), executed in order, each with a gate. The loop in CLAUDE.md applies to every step. A step's gate must pass, and its report must be written, before the next step begins. All test IDs are defined in docs/12. The tree must stay green at every boundary (invariant S3).

Conventions for the step cards: **Spec** lists what to read; **Work** the items; **Deliver** the files and behaviors; **Tests** the IDs to write first; **Gate** the commands and pass criteria; **Fallback** what to do if the gate cannot pass after the failure protocol.

## Overview

| Step | Title | Main output |
| --- | --- | --- |
| 00 | Bootstrap | Repo, tooling, Makefile, empty packages, import-rule test, work ledger |
| 01 | Scenario and catalogue | Pydantic scenario models, eleven presets, hashes |
| 02 | Keyed RNG | The draw function matching the conformance vectors |
| 03 | World state, hash, snapshot | State dataclasses, builders, hash, invariants |
| 04 | Demand, belts, boxes | Arrival draws, belt advance rules |
| 05 | Claw | Phase machine with grasp and drop effects |
| 06 | AMRs | Moves, pick, drop, sequential resolution |
| 07 | Tick assembly, masks, rewards | The full tick and the first golden trace |
| 08 | Observations | Layouts, levels, history, delay, dropout |
| 09 | Disruptions | Schedule, overlays, injection |
| 10 | Controllers | Pathfinding and five controllers plus human |
| 11 | Recorder and validators | Episode folders, tables, V1 to V13 |
| 12 | Replay and counterfactual | Exact replay, labels, V14 and V15 |
| 13 | PettingZoo and CLI | Environment wrapper, all commands |
| 14 | Throughput | Benchmark and optimization to the floor |
| 15 | Server and viewer | API, WebSocket, frontend, e2e |
| 16 | Native toolchain and bridge | CMake and nanobind skeleton, version handshake, static audit, backend selection |
| 17 | Native foundations | C++ keyed RNG, BLAKE2b, SHA-256, world structs, canonical JSON, load from canonical state |
| 18 | Native rules | C++ demand, belts, claw, AMRs, tick, masks, rewards, snapshot; contract tests on both engines |
| 19 | Native observations and disruptions | C++ observation levels, history, schedule generation, overlays, injection |
| 20 | Backend integration | Facade, CLI, environment, server and recorder on either backend; cross-backend equivalence |
| 21 | C ABI, sanitizers, performance | C header and C smoke test, sanitizer runs, performance gates |
| 22 | Final sweep and handoff | Seven journeys verified, packaging with the native module, README, final report |

## Step 00. Bootstrap

- **Spec:** docs/02, docs/03, CLAUDE.md.
- **Work:**
  1. Initialize git. Move the kit's README.md to `docs/KIT-README.md` (the product README is written at step 22). Create `work/` from `templates/` (STATUS, DECISIONS, BACKLOG, `briefs/`, `reports/`).
  2. Create `pyproject.toml` (src layout, console script, dependencies and dev dependencies from docs/02, ruff and mypy configuration, pytest markers `slow` and `e2e`, default timeout). Use uv if available; otherwise a venv and log it.
  3. Create the package skeleton in docs/03 with `version.py` holding the three version strings, empty modules with docstrings, `.gitignore`, and the `Makefile` with every target in docs/02 (frontend targets may print a clear "not yet built" message until step 15).
  4. Write the architecture test (T-ARCH-1) that parses imports with the standard library and enforces the layering table.
  5. Verify every third-party API you will use later is installed and inspect its version (PettingZoo, Gymnasium, FastAPI, pyarrow, typer, pydantic).
- **Deliver:** a repo where `make setup`, `make check` and `make test-fast` run and pass (with only T-ARCH-1 and a trivial import test).
- **Tests:** T-ARCH-1, T-ENV-0 (package imports and version strings).
- **Gate:** `make setup && make check && make test-fast` exit 0; `git log` shows the first commit.
- **Fallback:** if uv is unavailable use venv and pip; if a pinned package cannot install, use the nearest available version and log the decision.

## Step 01. Scenario and catalogue

- **Spec:** docs/04 (constants, layout), docs/06 sections 1 and 6, docs/09 section 6.
- **Work:** catalogue module (entity names, versions, event types and targets with their indices, constants, layout cells, allowed ranges); pydantic models for the scenario with strict validation; override merge with the overridable-field rule; scenario hash; the eleven preset files in `scenarios/`; `list_presets`, `load_scenario`.
- **Deliver:** `load_scenario("nominal")` and all eleven presets validate; helpful errors with field paths.
- **Tests:** T-SCN-1, T-SCN-2, T-SCN-3, T-CAT-1.
- **Gate:** `uv run pytest tests/unit/test_scenario.py tests/unit/test_catalogue.py -q` passes; `make check` clean.
- **Fallback:** none expected; simplify validation messages, never loosen rules.

## Step 02. Keyed RNG

- **Spec:** docs/07 section 2.
- **Work:** `rng.py` with `draw` and `draw_mod` exactly as specified; stream name constants.
- **Deliver:** the function, with docstrings stating the encoding.
- **Tests:** T-RNG-1 (the eight conformance vectors), T-RNG-2, T-RNG-3.
- **Gate:** `uv run pytest tests/unit/test_rng.py -q` passes, including all eight vectors; run it again with `PYTHONHASHSEED=1` and `PYTHONHASHSEED=2`.
- **Fallback:** none. A vector mismatch is a defect in the encoding; re-read the algorithm byte by byte.

## Step 03. World state, hash, snapshot

- **Spec:** docs/04 sections 2 to 4 and 7, docs/07 sections 3 and 4.
- **Work:** world dataclasses; the initial-world builder from a scenario; the canonical dictionary and state hash; deep snapshot and restore of the world; the invariant checker; test helper builders that construct worlds from a compact description (used by every later contract test).
- **Deliver:** world module, hash function, invariants function, `tests/helpers.py`.
- **Tests:** T-WLD-1, T-WLD-2, T-WLD-3, T-WLD-4.
- **Gate:** `uv run pytest tests/unit/test_world.py -q` passes.
- **Fallback:** none.

## Step 04. Demand, belts, boxes

- **Spec:** docs/04 sections 5 (Demand, Belts, Box lifecycle).
- **Work:** demand function (arrival draw, admission, rejection); belt advance (progress accumulation, front-to-back movement, A to B hand-off, B-before-A ordering); box status maintenance.
- **Deliver:** `dynamics/demand.py` and `dynamics/belts.py` as pure state-mutating functions with the specified signatures and no other side effects.
- **Tests:** T-DEM-1, T-DEM-2, T-BLT-1 to T-BLT-5.
- **Gate:** `uv run pytest tests/unit/test_demand.py tests/unit/test_belts.py -q` passes; `make check` clean.
- **Fallback:** none.

## Step 05. Claw

- **Spec:** docs/04 section 5 (Claw), docs/05 sections 2 and 3 (claw actions and masks).
- **Work:** the claw phase machine with exact timings, grasp failure and payload drop draws, staging wait, counters.
- **Tests:** T-CLW-1 to T-CLW-6.
- **Gate:** `uv run pytest tests/unit/test_claw.py -q` passes. The timeline test must show PICK at tick t, HOLDING at t+2, RELEASE at t+3, IDLE with the box in staging at t+7.
- **Fallback:** none.

## Step 06. AMRs

- **Spec:** docs/04 section 5 (AMRs), docs/05 sections 2 and 3 (AMR actions and masks).
- **Work:** moves with blocking, pick and drop rules, sequential id-order resolution, unavailable handling hook (overlay read), counters.
- **Tests:** T-AMR-1 to T-AMR-5.
- **Gate:** `uv run pytest tests/unit/test_amr.py -q` passes.
- **Fallback:** none.

## Step 07. Tick assembly, masks, rewards

- **Spec:** docs/04 section 6, docs/05 sections 3 and 5, docs/07 section 9.
- **Work:** mask computation for all agents; action sanitizing; the full tick in the exact order of docs/04 (without events and observations yet; use neutral overlays); reward components and per-agent scalars; the Simulator facade skeleton with `reset`, `step`, `privileged_state`, `state_hash`, snapshot and restore; the conservation checks after every step in debug mode; first golden trace for `nominal` with a scripted action source; the golden-trace generator command.
- **Deliver:** a working headless simulator with hand-scripted actions.
- **Tests:** T-TCK-1 to T-TCK-5, T-MSK-1 to T-MSK-3, T-RWD-1, T-GLD-1 (golden trace created and reproduced).
- **Gate:** `uv run pytest tests/unit tests/contract -q -m "not slow"` passes; the property test with 200 random-valid action sequences keeps all invariants; `PYTHONHASHSEED` variation test passes.
- **Fallback:** if a property test finds a rule inconsistency, fix the rule implementation to match docs/04; if the spec itself is ambiguous, log a decision with the choice and update the spec text.

## Step 08. Observations

- **Spec:** docs/05 section 4.
- **Work:** observation layout tables (field names to indices) in `observation/layout.py` used by controllers, tests and the viewer; builders for AMR and claw at levels 0, 1, 2; the history buffer (3 ticks), delay, keyed dropout, sensor mask; history in snapshot and restore; event refresh and history push wired into reset and step.
- **Tests:** T-OBS-1 to T-OBS-7.
- **Gate:** `uv run pytest tests/unit/test_observation.py tests/contract/test_leakage.py -q` passes; the perturbation test covers every field not in the layout.
- **Fallback:** none.

## Step 09. Disruptions

- **Spec:** docs/06 in full.
- **Work:** schedule generation exactly as specified (scripted first, then the tick loop with rule checks); event id assignment; overlays and the event refresh; human injection with validation; label helper structures (stage maps); wiring into the simulator.
- **Tests:** T-DIS-1 to T-DIS-8.
- **Gate:** `uv run pytest tests/unit/test_disruptions.py tests/contract/test_overlays.py -q` passes; preset sanity (at least one event in 8 of 10 seeds) passes; same seed gives an identical schedule across controllers.
- **Fallback:** none.

## Step 10. Controllers

- **Spec:** docs/08.
- **Work:** distance fields and next-move rule; the six controllers; registry; the runner that steps controllers against the simulator; calibration of the nominal baseline.
- **Tests:** T-CTL-1 to T-CTL-6.
- **Gate:** `uv run pytest tests/unit/test_controllers.py tests/integration/test_runner.py -q` passes. `fixed_roles` and `greedy_nearest` each deliver at least 80% of arrived boxes on average over `nominal` seeds 0..9.
- **Fallback:** if the 80% bar fails, diagnose first (it normally signals a rule bug). Only if the world is correct and the controllers match the spec may `arrival_permille` be lowered, to no less than 70, with a decision entry and a spec note.

## Step 11. Recorder and validators

- **Spec:** docs/07 sections 5 and 6, docs/09 section 2 (run_episode).
- **Work:** schema definitions for all tables; the recorder (captures row t at the start of step t, and the final row); atomic folder writing; summary computation; manifest; the reader; validators V1 to V13; `validation.json`; `run_episode` with recording.
- **Tests:** T-REC-1 to T-REC-5, T-VAL-1, T-VAL-2.
- **Gate:** `uv run pytest tests/unit/test_recording.py tests/unit/test_validators.py tests/integration/test_recording_all_presets.py -q` passes; every preset records and shallow-validates clean; each planted corruption is caught by the expected check id.
- **Fallback:** none.

## Step 12. Replay and counterfactual

- **Spec:** docs/07 sections 7 and 8, docs/06 section 7.
- **Work:** exact replay; counterfactual replay in both modes; label computation; V14 and V15; `labels.json` writer.
- **Tests:** T-RPL-1 to T-RPL-7.
- **Gate:** `uv run pytest tests/integration/test_replay.py -q` passes for every preset and every controller; counterfactual with a sensor_dropout removal leaves the state hash series identical.
- **Fallback:** none. A replay mismatch is a determinism bug; use skill `ff-debug` and `ff-determinism-guard`.

## Step 13. PettingZoo and CLI

- **Spec:** docs/09 sections 4 and 5.
- **Work:** the environment wrapper; the typer CLI with all commands, exit codes and the demo command; export to CSV; the bench command (basic version).
- **Tests:** T-ENV-1 to T-ENV-4, T-CLI-1 to T-CLI-4.
- **Gate:** `uv run pytest tests/integration/test_env.py tests/integration/test_cli.py -q` passes, including the PettingZoo parallel API test; `make demo` prints a summary and `OK`.
- **Fallback:** if the installed PettingZoo's API test requires a different return convention, follow the installed version and log a decision.

## Step 14. Throughput

- **Spec:** docs/12 section 5.
- **Work:** profile; remove avoidable allocation and repeated hashing in hot paths (for example compute the state hash only when requested, not every tick, unless recording); cache distance fields; avoid repeated dict building. Do not change behavior; golden traces must still match.
- **Tests:** T-PRF-1, T-PRF-2.
- **Gate:** `make bench` prints at least 1,500 ticks per second on `nominal`, fixed_roles, level 1, no recording; at least 400 ticks per second with recording on. All golden traces match. If the numbers cannot be met after profiling, the measured value becomes the floor with a decision entry, but not below 500 and 200 respectively.
- **Fallback:** as stated; the MVP is judged on correctness first.

## Step 15. Server and viewer

- **Spec:** docs/09 section 7, docs/10.
- **Work (backend):** FastAPI app, session manager with the async tick loop, human wait mode, injection, save, episode endpoints, static file serving, error mapping. **Work (frontend):** the Vite project, decoding, scene, panels, keyboard, replay mode; vitest tests; production build copied to the server static folder. Use skill `ff-frontend`.
- **Tests:** T-SRV-1 to T-SRV-7, T-UI-1 to T-UI-5, T-E2E-1.
- **Gate:** `uv run pytest tests/integration/test_server.py -q` passes; `make frontend-test` passes; `make frontend` builds; `make e2e` passes or prints the documented skip; `fleetforge serve` followed by a scripted HTTP check of `/` and `/api/scenarios` returns success.
- **Fallback:** if no Chromium can be installed, the e2e is replaced by the HTTP and WebSocket integration tests (these always run) and the skip is stated in the report.

## Step 16. Native toolchain and bridge

- **Spec:** docs/15 sections 1, 2, 7, 10, 11; docs/02 sections 2 and 4. Skill `ff-native-core`.
- **Work:**
  1. Check the toolchain: compiler version and C++20 support, cmake, ninja, a C compiler. Record versions. If anything is missing and cannot be installed from PyPI or the system package manager, follow the fallback.
  2. Switch the Python build backend to scikit-build-core and add `native/CMakeLists.txt` with the targets of docs/15 section 11 (`fleetforge_core`, `_native`, `ff_tests`, `ff_c_smoke`), the sanitizer option and the `FLEETFORGE_NATIVE` option. The module exposes only `versions()` for now. Keep a pure-Python install working.
  3. Write `fleetforge.native` (bridge, `available()`, `versions()`, the version handshake), the `BackendUnavailable` error and the backend resolver (explicit argument, then `FLEETFORGE_BACKEND`, then `auto`). Wire `backend` into the facade as an accepted argument that only `py` can satisfy until step 20.
  4. Write the `check.hpp` assertion harness and a first C++ test; add the Makefile targets `native`, `native-test`, `native-sanitize` (docs/02) and the pytest marker `native`.
  5. Write the static native audit (a pytest test scanning `native/src` and `native/include` for the forbidden constructs of docs/15 section 7) with a planted-defect self-test.
  6. Extend the architecture test for layer 7b.
- **Deliver:** `make native` builds the module and `import fleetforge._native` works; all earlier tests still pass.
- **Tests:** T-NAT-1, T-NAT-18; T-ARCH-1 updated.
- **Gate:** `make native && make native-test` pass; `FLEETFORGE_BACKEND=py make test-fast` passes; `make check` is clean; the report records compiler, cmake and nanobind versions.
- **Fallback:** if no C++20 toolchain can be obtained, write a decision entry, mark steps 16 to 21 `BLOCKED` with the reason, keep the Python path as the product, and continue at step 22 (J7 is reported as not verified). Never fake the native path.

## Step 17. Native foundations

- **Spec:** docs/15 sections 3, 5, 7, 8; docs/07 sections 2 and 3; docs/04 sections 2 and 4.
- **Work:** `ff::draw` and its moduli; BLAKE2b with an 8-byte digest parameter (not a truncated longer digest); SHA-256; world structs for every field of the canonical state; the initial-world builder from the flat config (docs/15 section 6) with a Python helper that flattens a resolved scenario; the canonical JSON writer; `load_canonical_state` in the binding; `state_hash`. Unit tests in C++ and Python tests through the binding.
- **Tests:** T-NAT-2, T-NAT-3, T-NAT-4, T-NAT-19.
- **Gate:** `make native-test` passes; the eight conformance vectors of docs/07 pass in C++; native canonical bytes and hashes equal Python's for the initial world of every preset and for at least 50 worlds taken from random Python rollouts.
- **Fallback:** if native hashing cannot be made byte-exact after the failure protocol, the native engine returns the canonical dictionary and Python hashes it (record the decision; the performance gate for hashing is waived, the equivalence contract is not).

## Step 18. Native rules

- **Spec:** docs/04 sections 4 to 7; docs/05 sections 2, 3 and 5 (masks and rewards); docs/15 section 7; skills `ff-native-core`, `ff-sim-rules`.
- **Work:** demand, belts, claw, AMRs, tick assembly in the exact order of docs/04 section 6, masks, rewards, the privileged vector, snapshot and restore, invariant checks as debug assertions. Observations and disruptions are not yet native: this step steps worlds with neutral overlays and fixed overlay values supplied through `load_canonical_state`. Make the rules contract tests of docs/12 run against both engines through a backend fixture; the native engine is constructed from the same test-helper worlds via `load_canonical_state`.
- **Tests:** T-NAT-5, T-NAT-6, T-NAT-7 (the scripted-action golden), T-NAT-15.
- **Gate:** `make native-test` passes; every rules contract test (T-DEM, T-BLT, T-CLW, T-AMR, T-TCK, T-MSK, T-RWD) passes on both engines; the step 07 golden reproduces on the native engine; the Python suite still passes.
- **Fallback:** a rule that cannot be matched after the failure protocol is documented with the smallest failing scenario in `work/DECISIONS.md`; the step is `BLOCKED` and the native backend stays disabled.

## Step 19. Native observations and disruptions

- **Spec:** docs/05 section 4; docs/06 sections 2 to 7 (labels stay in Python); docs/15 section 5.
- **Work:** observation building for all levels with the history ring buffer, delay and dropout keyed draws; event schedule generation from the flat config; the event refresh and overlays; human injection with reason codes; the event table export. Integrate with the tick so the native engine is complete.
- **Tests:** T-NAT-8, T-NAT-9.
- **Gate:** `make native-test` passes; observations, masks, rewards and components equal Python's over 100 seeds at each of the three levels with random valid actions; generated event tables equal Python's for every preset over 50 seeds; injection reasons match for the rejection cases of docs/12.
- **Fallback:** as step 18.

## Step 20. Backend integration

- **Spec:** docs/15 sections 4 and 10; docs/09 sections 2, 4, 5 and 7.
- **Work:** `NativeEngine` implementing the engine contract for the facade; `backend` through `Simulator`, `run_episode`, the recorder (manifest `backend`), replay, the PettingZoo environment, the CLI (`--backend`, including `demo`) and server sessions (body field and the viewer selector); the environment variable; `BackendUnavailable` messages. Tests that use the simulator accept a backend fixture; the slow cross-backend equivalence sweep is marked `slow`.
- **Tests:** T-NAT-10, T-NAT-11, T-NAT-14, T-NAT-16, T-NAT-17.
- **Gate:** `uv run pytest -m native -q` passes; the equivalence sweep of T-NAT-10 passes with zero mismatches; an episode recorded on one backend replays exactly on the other; the full Python suite passes with `FLEETFORGE_BACKEND=py` and with `FLEETFORGE_BACKEND=native`; `fleetforge demo --backend native` prints the same chain digest as `--backend py`.
- **Fallback:** if a surface (for example server sessions) cannot be made equivalent, leave `auto` resolving to py for that surface, record the limitation, and report `PASS WITH DEVIATIONS`.

## Step 21. C ABI, sanitizers, performance

- **Spec:** docs/15 sections 9, 11 and 12; docs/12 section 5.
- **Work:** `fleetforge_c.h` and `c_api.cpp`; `c_smoke.c`; sanitizer builds of the unit tests, the C smoke program and a 600-tick episode for every preset; profiling and optimization of the engine within the allowed list (docs/15 section 7); the native entries of `make bench`.
- **Tests:** T-NAT-12, T-NAT-13, T-PRF-3, T-PRF-4.
- **Gate:** `make native-sanitize` is clean; `make native-test` includes the C smoke test and passes; `make bench` prints the native engine-only and end-to-end rates and the speedup, meeting docs/12 T-PRF-3 and T-PRF-4. All golden traces and the equivalence sweep still pass after optimization.
- **Fallback:** if the performance floors are not met after profiling, the measured value becomes the floor with a decision entry (not below the stated minimums); correctness gates have no fallback.

## Step 22. Final sweep and handoff

- **Spec:** docs/12 section 6, CLAUDE.md, skill `ff-final-release`.
- **Work:** run everything; verify journeys J1 to J7 literally (J7 only where a toolchain exists, otherwise state so); build the wheel with the native module and install it in a clean environment, and also verify the pure-Python install path; write the product `README.md` (what it is, install, the three commands to run, journeys, limits, links to the specs); finalize golden traces, `work/` ledger and `BACKLOG.md`; write the final report.
- **Gate:** the acceptance checklist in docs/12 section 6 is entirely checked, with evidence recorded in `work/reports/step-16.md`.
- **Fallback:** items that cannot pass are documented as known limitations; nothing is hidden.

## After the MVP

Everything beyond this plan goes through the backlog and docs/13. The kit's loop is only complete once the final report is delivered.
