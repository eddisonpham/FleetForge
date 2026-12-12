# BACKLOG

Out-of-scope ideas, deferred work and discovered debt. Nothing here is built during the MVP.

### B-001: Native controllers and batched rollout generation
- Found at: step 14 (throughput)
- Description: The Python controller loop dominates end-to-end time; native controllers and batched multi-episode stepping would raise it by an order of magnitude.
- Roadmap match: 0.4 Throughput at scale
- Size: L

### B-002: GPU and WebAssembly kernels over the C ABI
- Found at: step 21
- Description: Experiment kernels and an in-browser simulator. Blocked on the C ABI being stable.
- Roadmap match: later
- Size: L

### B-003: Scenario builder in the 3D view
- Found at: step 15 (viewer)
- Description: Drag-and-drop entity placement and scenario versioning.
- Roadmap match: 0.5 Builder
- Size: L

### B-004: Second claw with its own conveyor hand-off
- Found at: step 25 (variable fleet)
- Description: A second claw needs a second independent line, staging cell and shelf drop, plus per-claw pick/transfer timers and a choice of which hand-off an AMR serves. Blocks a true variable claw count (D-023).
- Roadmap match: 0.5 Builder
- Size: L

### B-005: RESOLVED at step 33 (conveyor lines are a list; per-lane stations)
- Found at: step 26 (more conveyor belts); closed at step 33
- Description: The world held exactly two belts. Step 33 replaced them with `World.belts`, a list of chained lines of 1..5 cells; each line may own a load cell and an infeed pickup cell (a supply lane). The privileged vector, observations, faults, plants, controllers and the viewer all follow the list (D-035). `plant_l_shape` now runs three lines with three lanes and `plant_wide` three lines with six AMRs; both keep four AMRs busy at once.
- Roadmap match: 0.5 Builder
- Size: L

### B-006: RESOLVED at step 33 (scene modules)
- Found at: step 29 (code review); closed at step 33
- Description: `frontend/src/scene/renderer.ts` was 1,203 lines and mixed floor, stations, belts, props, agents and frame interpolation. It is now 350 lines of orchestration over `pieces.ts` (geometry helpers), `floor.ts` (plate and conveyor runs), `stations.ts` (station pads, props, claw), `site.ts` (environment dressing) and `agents.ts` (AMR bodies, markers, delivered stack).
- Roadmap match: 0.5 Viewer
- Size: M

### B-007: RESOLVED at step 31 (shared stall breaker; goldens regenerated)
- Found at: step 30 (robot diagnosis); closed at step 31
- Description: Both heuristics used to park on the pickup and drop cells with no way out of a head-on block and delivered 0 boxes in 400 ticks while every invariant held. Step 31 added the shared three-tick stall breaker, the crew-capacity rule and always-candidate pickup ranking, and regenerated `nominal_greedy_nearest.json` and `nominal_recovery_aware.json` deliberately (D-033). Both now deliver 51 boxes per 600 ticks and 31 per 400 ticks on every plant.
- Roadmap match: 0.4 Throughput at scale
- Size: S

### B-008: PARTIAL at step 33 (lanes employ crews; fleets larger than lanes + 1 still park)
- Found at: step 30 (robot diagnosis); partially closed at step 33
- Description: A supply lane now employs one AMR, so a plant with three lanes works four AMRs (three suppliers plus one taker) instead of two. The taker side is still one staging pickup and one shelf drop, and the infeed buffer still holds six boxes, so `lanes + 1` is the crew cap and any extra AMR parks by design. Employing six AMRs needs more takeaway stations (B-004's second claw and its own staging/shelf) or a faster infeed; nothing in the current spec supports it.
- Roadmap match: 0.5 Builder
- Size: L

### B-009: RESOLVED at step 32 (one hash per tick, optional shallow validation)
- Found at: step 30 (profiler tool, `scripts/profile_sim.py`); closed at step 32
- Description: Recording spent 0.080 s of 0.198 s re-validating the episode it had just written and hashed every tick twice. Step 32 passes the runner's hash into `record_step`, observes the final row only when missing, and lets benchmarks skip the write-time pass (D-034). Measured 3,032 -> 7,766 ticks/s with recording; headless unchanged at about 12,100 ticks/s.
- Roadmap match: 0.4 Throughput at scale
- Size: S

### B-012: The builder paints at most two supply lanes
- Found at: step 38 (second lane delivered)
- Description: `Infeed pick 2` and `Belt load 2` add one more lane, so a hand-built floor can feed
  two lines from two pickups. A third lane still needs a layout document written by hand, and the
  runtime pairs load cell `k` with line `k`, so a lane cannot attach to an arbitrary later line.
  A lane-per-line tool set (or a lane index picker) would close this.
- Roadmap match: 0.5 Builder
- Size: M

## B-013: RESOLVED at step 40 (SQLite index beside the runs folder)
- Found at: step 39; closed at step 40
- Description: episodes are immutable folders (`manifest.json`, Parquet tables, `summary.json`), and the episode list re-read all three files of every run on every request. `recording/index.py` now keeps `runs/.index.sqlite` with one row per episode (counters, revenue, cost, profit, events, validation, mtime), rebuilt only when a manifest changes, and `GET /api/episodes` filters and sorts from it (`scenario`, `sort`, `limit`). The index is derived: delete it and the next call rebuilds it. SQLite is in the standard library, so no dependency was added (D-049).
- Why: history and comparisons stay fast as runs accumulate.

## B-014: Cache derived episode views
- Description: `read_episode` re-reads Parquet on every request. A bounded in-process cache keyed by episode id and mtime would cut replay and validation latency. Not needed at the current sizes (600 ticks, one viewer).
- Why: performance only; no behaviour change.

## B-015: Material recipes beyond pairs
- Description: products are assembled from two raw materials. A recipe table with three inputs, a per-recipe cycle time, and a choice of which recipe to run would make the factory closer to a production chain. Out of scope for this release (docs/01).
- Why: a larger world model, and the agents, masks and rewards would need a new action.

## B-016: Sessions outlive a crashed client
- Description: a session lives until DELETE or 30 idle minutes, and the cap is 8. A tab that dies without `pagehide` keeps its slot. A shorter idle limit, or freeing a session when its last socket closes, would remove the need for a restart.
- Why: availability only; the viewer sends a keepalive DELETE on a normal close.

## B-017: The inject form does not know the scenario severity band
- Description: the form clamps severity to 0..1000 for every type. A slowdown whose band is 300..700 accepts 1000. Reading `disruptions.bands` from `/api/scenarios/{name}` and clamping to it would match the generated events.
- Why: polish; the event is legal and recorded either way.

## B-018: Toasts stack
- Description: a run of rejected clicks leaves every toast on screen. An auto-dismiss timer and a fixed stack limit would keep the corner readable.
- Why: visual only.

## B-019: Controllers ignore the second offload pad — DONE at step 42
- Description: `fixed_roles`, `dispatch`, `greedy_nearest` and `recovery_aware` navigated to the primary pad only.
- Done: each taker works its own takeaway post and drops on its own pad; `dispatch` also uses the second staging pickup cell. Every two-pad plant is checked to stand on both pads (`test_both_offload_pads_are_used`). See D-055.

## B-020: Factories with several claws and refinement machines (NOT DONE)
- Found at: step 41; owner request
- Description: the owner asked for Factorio-style features: more claw stations (so AMRs have more stations to serve) and refinement machines that turn one product into a better one, plus conveyor kinds with routing. Three of those need a new world model, not a layout option: a second claw is a second agent (agent list, observation vectors of fixed length 34/28, masks, rewards, PettingZoo spaces, recorder schema, goldens); a refinery is new hashed state and a new status; a router is a new belt rule and new state (or a box-id rule) and a validator that allows branched hand-offs.
- What was done instead, in this pass: multiple offload pads (D-052) and four new example runs on two new plants with 3-4 supply lanes and 6 robots, measured at 17,831 / 20,449 / 15,003 / 14,794 credits.
- Why not now: it is a v0.2 core change with a schema and golden regeneration, and it cannot be half-wired (S3). The next step 42 should start with the belt kinds (cheapest, no agent change), then the refinery, then the second claw.
