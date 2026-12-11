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

### B-005: Three or more independent conveyor lines
- Found at: step 26 (more conveyor belts)
- Description: Replace the two-belt world state with a list of lines, per-line slots in the privileged vector, per-line observation fields, a hand-off graph and viewer decoding. Needed before any plant can show more than two simulated belts.
- Roadmap match: 0.5 Builder
- Size: L

### B-006: Split the viewer renderer into scene modules
- Found at: step 29 (code review)
- Description: `frontend/src/scene/renderer.ts` is ~1,200 lines and mixes floor, stations, belts, props, agents and frame interpolation. Extract props/fixtures and conveyor builders into modules and keep the renderer as the frame orchestrator, so new floor entities do not keep growing one file.
- Roadmap match: 0.5 Viewer
- Size: M

### B-007: RESOLVED at step 31 (shared stall breaker; goldens regenerated)
- Found at: step 30 (robot diagnosis); closed at step 31
- Description: Both heuristics used to park on the pickup and drop cells with no way out of a head-on block and delivered 0 boxes in 400 ticks while every invariant held. Step 31 added the shared three-tick stall breaker, the crew-capacity rule and always-candidate pickup ranking, and regenerated `nominal_greedy_nearest.json` and `nominal_recovery_aware.json` deliberately (D-033). Both now deliver 51 boxes per 600 ticks and 31 per 400 ticks on every plant.
- Roadmap match: 0.4 Throughput at scale
- Size: S

### B-008: Extra AMRs have no work on a single-station plant
- Found at: step 30 (robot diagnosis)
- Description: Every plant has one infeed cell, one belt entry, one staging cell and one shelf drop, so at most two AMRs can work at once; the other four park. Step 31 made that explicit (`WORK_CELLS`, docs/08 section 2) so no fleet jams, but the example fleets of 4-6 AMRs still show parked robots. Real work for them needs more than one independent work cell per plant, i.e. B-005 (three or more conveyor lines, each with its own stations).
- Roadmap match: 0.5 Builder
- Size: L

### B-009: Recording spends more time validating than simulating
- Found at: step 30 (profiler tool, `scripts/profile_sim.py`)
- Description: 600 nominal ticks run at 11,316 ticks/s headless and 2,852 ticks/s with recording. The profile splits the recording run into `finish` 0.102 s (of which `validate_shallow` 0.080 s re-reads the written episode), the tick itself 0.066 s, and 1,202 `state_hash` calls at 0.056 s because the runner and the recorder each hash every tick. Recording could roughly double by passing the runner's hash into `record_step` and by making the shallow re-validation optional for benchmark runs.
- Roadmap match: 0.4 Throughput at scale
- Size: S
