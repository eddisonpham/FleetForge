# STATUS

Last updated: 2026-12-12, agent allocation rework (step 42)
- Step 42 (agent allocation) is complete. The owner reported that agents stood on the wrong
  platforms, jammed and sat idle. Cause: the roster parked every robot above the post count, and
  the extra offload pads were marked as blocked cells, so no robot could stand on them. Fixed:
  posts (`controllers/allocation.py`), a roster matched by distance, a second staging pickup and
  pad on every plant, a load cell on every line, turn taking on the shared queues, a queue fuse,
  a committed detour and a rotated sidestep (D-055). Measured on all 11 plants at 400 ticks: 15
  deliveries each (14 on `plant_express`), 0 frozen carriers, blocked moves 0-4 (was 0-95); busy
  share 98% of robot ticks on `plant_express` and `plant_compact`. Tree green: 568 Python tests,
  40 viewer tests, ruff, mypy, tsc. Examples: 13 runs, 305 products, 233,358 credits.
  Not built (B-020): several claw stations, refinement machines, routed conveyor kinds.
- Step 41 (hardening and factory floors) is complete with a deviation. Adversarial probes
  (`work/ADVERSARIAL.md`) found 19 server and 12 viewer failure modes; every one is either fixed
  (D-053, D-054) or logged. The tree is green: 485 Python tests, 40 viewer tests, ruff, mypy and
  tsc clean. Two new plants (`plant_hub`, `plant_express`) with a second offload pad each
  (D-052) and four new example runs: 13 runs, measured profit 239,192 credits, 310 shipped.
  Not built (B-020): several claw stations, refinement machines and routed conveyor kinds.

## Current position
- Step 40 (profit, index and viewer) is complete. The assembler builds the most valuable pair in its buffer (D-047); the van returns every 60 ticks and dispatch always keeps one taker, so every example shift now ends with 0 products on the shelf (D-048). Nine example runs: total net profit 139,821 -> 171,115 credits, shipments 197 -> 222. `runs/.index.sqlite` indexes every episode and `GET /api/episodes` gains `scenario`, `sort` and `limit` (D-049); `GET /api/examples` serves the nine example runs with their measured profit (D-050). The viewer draws one colour per recipe and a legend that counts products live (D-051). All 14 goldens were regenerated on purpose.
- Step 39 (materials and economics) is complete. Three raw materials (wood, metal, plastic) combine in an assembler into six products; the shelf is a real buffer and a delivery van ships products out of the building; every episode and every live frame reports revenue, costs and net profit (D-044, D-045). The viewer draws products on real shelf cells, shows the van, colours boxes by material, leads the Metrics panel with shelf stock, products, shipments and profit, and uses a generated logo (D-046). Measured on nominal seed 7 at 600 ticks: 38 admitted, 17 combined, 17 delivered, 15 shipped, revenue 13,700, cost 4,254, profit 9,446; all 14 goldens were regenerated on purpose.
- Current step: 38 Second supply lane in the builder — complete (D-038). Steps 22 to 37 are complete.
- Black-box swarm: `work/swarm/master.py` runs nine isolated agents (107 cases) in parallel against the installed CLI, the real HTTP/WebSocket server, the built viewer in Chromium, and the documented Python API. Measured 107 passed, 0 failed, 0 skipped in 190 s. The master refuses to pass when a planned case did not run, and each stage of the pipeline has at least one case. Two product bugs surfaced and are fixed with tests: `sensor_dropout` injections always failed from the viewer (the `agents` count was not sent, and the field defaulted to 7 on a two-AMR floor), and `native_available` reported true while the native backend refused to run, which also made `fleetforge bench` exit 2 (D-041 to D-043).
- Recording finding: the runner and the recorder hashed every tick separately and every save re-validated the episode it had just written. Recording now hashes once per tick and benchmarks skip the write-time pass: 3,032 -> 7,766 ticks/s on a 600-tick episode (+156%), headless unchanged at about 12,100 ticks/s, episode content and chain digests identical.
- Controller finding: `fixed_roles`, `greedy_nearest` and `recovery_aware` delivered 0 boxes in 400 ticks on every plant (0 on the default layout for the two heuristics) while conservation passed. A carrier blocked on a full belt slot held the only approach to staging; 4-6 AMR crews queued on one pickup cell; the heuristics excluded unstocked pickups so every AMR chose the same cell. All three causes are fixed in shared controller code: 31 deliveries per 400 ticks on all nine plants plus the default floor, 0 blocked moves, 0 frozen carriers. Five golden traces were regenerated deliberately; greedy/recovery went 0 -> 51 deliveries per 600 ticks.
- Robot finding: goal cells are now layout-derived and the `dispatch` planner (one supplier, one taker, deadlock breaker) replaced the crew assignment in the example runs. Measured 51 deliveries per 600 ticks on every plant, up from 0-2. `greedy_nearest` and `recovery_aware` still deadlock and are pinned by their goldens (B-007); extra AMRs park because a plant has one work cell (B-008).
- Tree state: green (`ruff check src tests`, `mypy`, 288 Python tests, 24 viewer tests, `work/walkthrough.py` 18/18, `work/builder_check.py` 23/23, `work/examples_check.py` 66/66, nine distinct example canvases). Viewer: nine example runs that each simulate a different plant layout (L, zigzag, dual line, loop, compact, wide, serpentine, dock, switchback; ten-cell turning conveyor systems, 4-6 AMRs) plus physical pallets, bins, chargers and barriers (slat/roller/trough/panel conveyors, pallet/hopper/cart infeed, pallet/rack/bin storage, floor treatment, 0/90/180/270 orientation, per-run AMR and claw), plus a 20x12 floor builder that paints both belt paths, the seven stations, shelf cells, obstacles, pallets, bins, chargers, barriers and two to four AMR starts and runs a real session on the result.
- Native core: step 36 is complete. `native/` builds five targets (static engine, C ABI, nanobind
  module, C++ tests, C11 smoke test) with `/W4 /WX`; `fleetforge._native.versions()` reports
  simulator, catalogue, schema and abi, and the bridge checks all four. The engine has no rules
  yet, so `ENGINE_READY` is false, `auto` resolves to `py` and an explicit `native` request raises
  `BackendUnavailable`. Toolchain: MSVC 14.50 (VS 2026 BuildTools 18.5.2), CMake 4.1.3,
  Ninja 1.13.2, nanobind 3.1.0, Python 3.13.12 (D-039).
- Fault targets now follow the layout: lines 0..n-1, then claw, AMRs, demand and sensor, so any
  line of a three- or four-line plant can be faulted while the two-line default keeps indices
  0..6 and its goldens (D-037). The builder can paint a second supply lane (D-038).

## Step ledger
| Step | Title | Result | Report |
| --- | --- | --- | --- |
| 00 | Bootstrap | PASS | work/reports/step-00-05.md |
| 01 | Scenario and catalogue | PASS | work/reports/step-00-05.md |
| 02 | Keyed RNG | PASS | work/reports/step-00-05.md |
| 03 | World state, hash, snapshot | PASS | work/reports/step-00-05.md |
| 04 | Demand, belts, boxes | PASS | work/reports/step-00-05.md |
| 05 | Claw | PASS | work/reports/step-00-05.md |
| 06 | AMRs | PASS | work/reports/step-06-10.md |
| 07 | Tick assembly, masks, rewards | PASS | work/reports/step-06-10.md |
| 08 | Observations | PASS | work/reports/step-06-10.md |
| 09 | Disruptions | PASS | work/reports/step-06-10.md |
| 10 | Controllers | PASS | work/reports/step-06-10.md |
| 11 | Recorder and validators | PASS | work/reports/step-11-14.md |
| 12 | Replay and counterfactual | PASS | work/reports/step-11-14.md |
| 13 | PettingZoo and CLI | PASS | work/reports/step-11-14.md |
| 14 | Throughput | PASS | work/reports/step-11-14.md |
| 15 | Server and viewer | PASS | work/reports/step-15.md |
| 16 | Native toolchain and bridge | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 17 | Native foundations | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 18 | Native rules | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 19 | Native observations and disruptions | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 20 | Backend integration | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 21 | C ABI, sanitizers, performance | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 22 | Final sweep and handoff | PASS WITH DEVIATIONS | work/reports/step-22.md |
| 23 | Data-driven layouts, path-based belts | PASS | work/reports/step-23.md |
| 24 | Custom-layout sessions and floor builder | PASS | work/reports/step-24.md |
| 25 | Variable fleet size (2-4 AMRs) | PASS | work/reports/step-25.md |
| 26 | Six simulated example plants | PASS | work/reports/step-26.md |
| 27 | Nine example systems and placed objects | PASS | work/reports/step-27.md |
| 28 | Ten-cell systems and 4-6 AMR example fleets | PASS | work/reports/step-28.md |
| 29 | Performance and simplification pass | PASS | work/reports/step-29.md |
| 30 | Robot liveness and builder prop placement | PASS | work/reports/step-30.md |
| 31 | Controller liveness on every plant | PASS | work/reports/step-31.md |
| 32 | Recording throughput | PASS | work/reports/step-32.md |
| 33 | Conveyor lines as a list, per-lane stations, scene modules | PASS | work/reports/step-33.md |
| 34 | Split layout model, validation and payload | PASS | work/reports/step-34.md |
| 35 | Builder paints up to four conveyor lines | PASS | work/reports/step-35.md |
| 36 | Native toolchain and bridge | PASS | work/reports/step-36.md |
| 37 | Fault any conveyor line | PASS | work/reports/step-37.md |
| 38 | Second supply lane in the builder | PASS | work/reports/step-38.md |
| 39 | Materials, assembly, delivery van and profit | PASS | work/reports/step-39.md |
| 40 | Profitable recipes, episode index and per-recipe viewer | PASS | work/reports/step-40.md |

## Last gate results
- `uv run ruff check src tests scripts` — All checks passed
- `uv run ruff format --check src tests scripts` — 109 files already formatted
- `uv run mypy` — Success: no issues found in 75 source files
- `uv run pytest -p no:cacheprovider` — 458 collected, exit 0, no failures (includes the Playwright e2e and the native bridge, bench and audit tests); all 14 goldens reproduce after the deliberate regeneration in step 40
- `uv run python work/swarm/master.py` — 107 passed, 0 failed, 0 skipped of 107 across nine parallel agents in 314 s; the six Python agents finish in 27 s, the three browser agents take 157 s, 66 s and 37 s. Report: `work/swarm/report.md`.
- `uv run python scripts/build_native.py --test` — five targets build with `/W4 /WX`; `100% tests passed, 0 tests failed out of 2`
- `cd frontend && npx vitest run` — 33 passed; `npx tsc --noEmit` clean; `npm run build` and `scripts/copy_frontend.py` clean
- `scripts/diagnose.py --ticks 400` — all nine plants plus `default_workflow` deliver 31 boxes with 0 frozen carriers for all four navigating controllers
- `work/builder_check.py` — 23/23 browser checks: builder opens with 240 cells and 16 tools, empty floor blocks start, painted obstacles and a hand-painted L-shaped belt reach the server intact, both floors run, four AMR starts produce five agents and five agent cards, the episode saves; no console errors
- `work/examples_check.py` — 66/66: each of the nine example runs starts its own named plant with a full ten-cell two-line conveyor, lists 5-7 agents (4-6 AMRs plus the claw), advances the simulation, carries placed objects and paints a distinct floor; no console errors
- `work/check_envs.py` — six example runs render six distinct canvases, no page errors, twice in a row on one server (no 409 after the session-close fix)
- `work/walkthrough.py` — 18/18 end-to-end viewer and API checks, zero console errors; found and fixed the 100vh clipping that hid the agents panel with replay open
- `uv run fleetforge bench` — 7,782 ticks/s (no recording); 2,742 ticks/s recording
- Golden traces: 14 files, all reproduce (digest, counters, 100-tick samples)

## Next action
Steps 39+: port the world rules into `native/src` one module at a time, per `work/briefs/step-36.md`
and docs/15 section 5 (engine operations), comparing against the Python reference with differential
tests. `ENGINE_READY` stays false until the equivalence sweep passes; never turn it on early.

The builder's second lane is one lane only (B-012); fleets larger than lanes + 1 still park (B-008).
Not in scope: a second claw (docs/01 section 3). Post-MVP work is in work/BACKLOG.md.
