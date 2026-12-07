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
