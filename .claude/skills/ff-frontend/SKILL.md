---
name: ff-frontend
description: Use when building the FleetForge browser viewer (step 15). Gives the recipe for the Vite and TypeScript project, state decoding, the Three.js isometric scene, panels, human control, replay, tests and the build copy.
---

# ff-frontend

Read docs/10 (viewer) and docs/09 section 7 (protocol) first. The viewer is a thin client: it draws what the server sends and sends commands back. It contains no simulation rules.

## Build order (each stage ends testable)

1. **Project skeleton.** Vite, TypeScript strict mode, vitest, a single `styles.css`. `npm run build` must produce `dist/` and `make frontend` copies it into `src/fleetforge/server/static/`.
2. **Model.** `types.ts` for protocol messages. `state.ts` decodes the 53-entry vector into named fields using one index table that mirrors docs/09 section 3 exactly. Test every index (T-UI-1).
3. **Layout and projection.** `layout.ts` builds cell types from the hello payload. Pure functions convert grid cells to scene coordinates and to screen coordinates for the DOM labels (T-UI-2).
4. **Scene.** `renderer.ts` creates the orthographic camera at azimuth 45 and elevation about 35, fits the grid, and runs one render per animation frame. `entities.ts` creates meshes once and updates them from decoded state each frame. Procedural geometry only; reuse geometries and materials.
5. **Animation.** `animation.ts` interpolates AMR positions and belt box positions between the previous and current frame over one tick duration; if the tick rate is high, skip interpolation.
6. **Networking.** `ws.ts` wraps the WebSocket with typed messages, automatic reconnect with backoff, and a clear connection banner. `api.ts` wraps REST calls and surfaces `error` and `detail`.
7. **Panels.** Controls (scenario, seeds, level, controllers, speed, play, step, reset, save), metrics, agents, event timeline and log, injection form. Plain DOM, real buttons, labels, keyboard focus order.
8. **Human control.** `keyboard.ts` maps keys to action codes for the focused agent, queues exactly one action per press, and respects wait mode (T-UI-3). Show the mask-derived legal actions.
9. **Replay.** Episode list, chunked frame loading (up to 1000 frames per request), scrubber, step, verify replay, counterfactual form.
10. **Polish and tests.** Hidden-faults toggle, banner for the assumptions note, no console errors. Finish vitest tests T-UI-1 to T-UI-5.

## Rules of thumb

- The scene is driven only by the decoded state. Never keep authoritative game state in the scene objects.
- All message builders and parsers are pure functions with tests (T-UI-4).
- Never mutate server data; copy before decoding.
- Frame the camera so the whole 20 by 12 grid is visible at 1280 px width; keep at most about 150 meshes.
- The hidden-fault overlay uses privileged data from the state vector; it must be a toggle and never alter anything else.
- Dispose of Three.js resources when switching sessions to avoid leaks.

## Verifying visually

If a Chromium build is installable, write the e2e smoke test (T-E2E-1) and capture a screenshot after the tick passes 10; confirm the canvas is not blank by sampling pixels. If not, rely on the integration tests and say so in the report.

## Palette (consistent with docs/10)

Waiting box amber, on belt blue, held violet, staging green, carried orange, delivered white, dropped red; amr_0 teal, amr_1 purple; slowdown orange, jam red, claw fault yellow, AMR unavailable gray with a red cross, sensor dropout dashed outline. Never rely on color alone: add shapes or labels.
