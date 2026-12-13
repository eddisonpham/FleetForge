# 10. Viewer specification

The viewer is a browser application served by the server. It shows the simulation in an isometric 3D scene, lets a person run, pause, step, take control, inject disruptions, save, and replay. It is a client of the server protocol (docs/09 section 7) and contains no simulation rules.

## 1. Technology and structure

TypeScript, Vite, Three.js, plain DOM panels. No UI framework, no CSS framework, no external assets or fonts: all geometry is procedural and all styling is one stylesheet. Build output is copied to `src/fleetforge/server/static/`.

```
frontend/
  index.html  package.json  tsconfig.json  vite.config.ts  vitest.config.ts
  src/
    main.ts                 bootstrap and mode switching (live, replay)
    api.ts                  REST client
    ws.ts                   WebSocket client with reconnect and message types
    model/types.ts          protocol and state types
    model/state.ts          decode the privileged vector into named fields
    model/layout.ts         cell types and constants from the hello payload
    scene/renderer.ts       Three.js scene, camera, render loop
    scene/entities.ts       meshes and per-frame updates
    scene/palette.ts        colors
    scene/animation.ts      interpolation between frames
    ui/controls.ts          scenario, controllers, speed, play, step, reset, save
    ui/panels.ts            metrics, rewards, agent status
    ui/events.ts            event timeline and log, injection form
    ui/replay.ts            episode list, scrubber, verify, counterfactual
    ui/keyboard.ts          key mapping and human action queue
    styles.css
  tests/                    vitest unit tests
```

## 2. Scene

- Camera: orthographic, isometric. Azimuth 45 degrees, elevation about 35 degrees, looking at the center of the 20 by 12 grid. The view fits the grid in the canvas on resize. Mouse wheel zooms between 0.6 and 2.5 times; right-drag pans. No free rotation in the MVP.
- Cell size 1 unit; heights are small (belt slabs 0.15, shelf 1.2, claw 1.0, AMR 0.35).
- Floor: a 20 by 12 tile grid with a subtle checker. Special cells (infeed pick, belt load, staging pick, shelf drop) have colored floor markers with small labels in the DOM overlay.
- Static entities: infeed buffer (open crate), belts A and B (dark slabs with slot markings), claw base (post with an arm), staging (small platform), shelf (a stack with shelves), obstacles (gray blocks), border walls (low).
- Dynamic entities, driven by the state vector each frame:
  - Boxes: small cubes. Raw boxes take the colour of their material by id modulo 3 (wood brown, metal steel blue, plastic mint). Each product recipe has its own colour: crate amber, panel violet, bin teal, plank rose, ingot slate, shell orange (D-051). A live frame carries `box_materials`; a replay rebuilds the same map from `boxes.parquet`, so a box never changes colour between live and replay. Consumed, dropped and shipped boxes are removed from the scene.
  - Storage: delivered products rest on the shelf cells, one per cell per layer (up to twelve), coloured per recipe from the live product mix, and disappear as the delivery van takes them. They never float: a product is drawn only on a real shelf cell.
  - Legend: one chip per material (three raw, six products). The product chips show the count made so far in the current frame and update live; in replay they show the recorded product mix. The example run cards show each run's measured net profit.
  - Delivery van: a white truck with a blue stripe and one crate per loaded product. It waits off the floor and slides into the dock beside the shelf while it is docked (state `van_phase`).
  - Belts: box positions from slot indices, interpolated along the belt using the progress value so motion looks continuous at belt speed.
  - Claw arms: one gantry and carriage per claw station, each drawn over its own base and animated by that claw's phase (IDLE raised, ACQUIRING lowering toward its line's final slot, HOLDING raised with the box, TRANSFERRING swinging toward staging, RELEASING lowering over staging).
  - AMRs: low rounded body with a colored stripe (amr_0 teal, amr_1 purple) and a marker for human control. Position interpolates between frames over one tick duration.
- Disruption indication (privileged overlay, toggle "Show hidden faults", default on): a pulsing colored ring or tint on the affected entity: belts orange (slowdown) or red (jam), claw yellow, AMR gray with a red cross, refiner amber on a machine breakdown, demand surge as a banner over the infeed, sensor dropout as a dashed outline on the affected agents. When the toggle is off the scene shows only physical consequences (stopped boxes, idle AMRs).

## 2.1 Factory floors

The scene is layout-driven, not fixed to the default floor:

- Every spawn point gets its own buffer and pickup pad, so a three-spawn plant shows three queues.
- Every claw station gets its own gantry and carriage; two claws unload two lines at once.
- A refiner is drawn as a warm machine housing on its belt cell, with a status lamp. While a `machine_breakdown` event is active the housing tints amber; the boxes behind it stop, which is the visible shutdown.
- A merge is drawn as the receiving line's entry cell where two lines meet. Boxes are placed from their own line's slots, so a collision that keeps one box at the end of its source line is visible.
- The privileged vector carries explicit counts for spawns, claws and refiners (docs/09 section 3). The decoder reads those counts, so no floor needs a hard-coded state length and a custom floor renders the same way as a shipped plant.
- Performance: fewer than 150 meshes in total; reuse geometries and materials; one render per animation frame; no shadows beyond a simple blob shadow plane. Target 60 frames per second on a laptop.

## 3. Panels

| Panel | Content |
| --- | --- |
| Top bar | Mode switch (Live, Replay), scenario selector (presets with tier), seed fields, observation level selector, backend selector (auto, py, native; native shown only when the server reports it available), controller per agent (all registry ids plus Human), Start session button |
| Transport | Play, Pause, Step, Speed selector (1, 2, 5, 10, 30 ticks per second), Reset, Save episode |
| Metrics (right) | Tick and horizon, boxes waiting, shelf stock, products made, van shipped, net profit, revenue, cost, arrivals, rejected, dropped, blocked moves, invalid actions, demand multiplier, active events |
| Agents (right) | Per agent: controller, last action and whether valid, who is in control, and in human control the legal actions highlighted from the mask |
| Events (bottom) | Timeline strip of events along the horizon (colored by type, with the current tick marker), plus a log list with id, type, target, onset, end, source |
| Inject (bottom) | Type, target, duration, severity (shown only where applicable), Inject button; rejection reasons appear as a toast |
| Replay | Episode list with delivered, event count, validation status; scrubber over ticks; frame step buttons; "Verify replay" button; counterfactual form (event selector, mode) with a results table |
| Banner | Connection state, `waiting for human action` notices, and the assumptions note ("Event rates, severities and durations are synthetic design assumptions.") |

## 4. Human control

- Tab cycles the controlled agent among those taken by "Take control". Arrow keys or WASD for moves, E for PICK, R for DROP (AMRs) or RELEASE (claw), Space for NOOP.
- For the claw, E is PICK and R is RELEASE.
- A key press queues one action for the next tick. In wait mode the session advances as soon as the action is sent, so play is turn-based; with the toggle off, the session runs on the clock and the latest queued action is used (or NOOP).
- Illegal actions are not blocked client-side; the mask is shown, the server sanitizes, and the invalid counter reflects it.

## 5. Replay mode

Loads an episode through the REST endpoints (frames in chunks of at most 1000), shows the same scene from recorded states, allows scrubbing, stepping, and playing at the same speeds, and shows the recorded actions and events. "Verify replay" calls the replay endpoint and shows the match result. The counterfactual form shows, for the chosen event, the per-stage deficit and the first divergence tick returned by the server. Replay never runs the simulation in the browser.

## 5.1 Control guardrails

Every control reflects what the server can honour right now (D-053):

- With no session, Play, Pause, Step, Reset, Save, Inject and the speed select are disabled.
- While a session starts, Start reads "Starting…" and ignores further clicks, so one click is
  one session.
- Starting a run (Start or an example card) while another run has ticks asks for confirmation.
- Save pauses the run, writes once, then disables itself; Play and Step stay disabled until
  Reset, and the panel says "Saved. Press Reset to run again."
- The inject form clamps duration to 1..600 and severity to 0..1000, and the button ignores
  repeat clicks for 600 ms.
- Load is disabled while a replay loads, replay stepping is ignored outside Replay mode, and a
  replay with fewer robots than the live session lists only its own agents.

## 6. Quality bar

- No console errors or unhandled promise rejections in normal operation.
- All state decoding (the privileged vector of docs/09 section 3, read from its explicit block counts and rejecting a vector that ends before the overlay block), layout mapping, keyboard mapping and protocol message construction are pure functions covered by vitest tests.
- Responsive from 1280 px wide; panels collapse below that.
- Basic accessibility: buttons are real buttons with labels, focus order is logical, status text is not color-only.
- Works in current Chromium and Firefox.
