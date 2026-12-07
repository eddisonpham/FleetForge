# Step 15: server and viewer

STEP 15: Server and viewer: PASS

Delivered:
- FastAPI server: `GET /api/health`, `/api/scenarios[/{name}]`, session create/status/delete/
  save, episode list/detail/frames/validate/replay/counterfactual, and the WebSocket session
  protocol (play, pause, step, speed, take/release control, human action, inject, reset, save).
- Session manager with an 8-session cap, idle expiry, human wait mode, recording on save.
- Isometric Three.js control deck in the "Industrial Control Deck" theme: dark graphite panels,
  hard 2px edges, safety-orange accents, monospace labels; belts, gantry, AMRs, box statuses,
  fault tinting, event timeline, injection form, replay scrubber, verification and
  counterfactual labels, keyboard driving.

Evidence:
- `tests/integration/test_server.py` — 8 tests covering REST, WS, human control, injection,
  save, frames, validation, replay, counterfactual, errors and the session cap: passed.
- `tests/e2e/test_viewer.py` (Playwright) — start, play, pause, speed, inject, take control,
  keys, save, replay load, scrub, verify replay, counterfactual: passed, no console errors.
- `npx vitest run` — 12 tests; `tsc --noEmit` clean; Vite build 496 kB (128 kB gzip).
- Visual inspection at 1600×1000: `work/screenshots/live.png`, `work/screenshots/replay.png`
  (ignored, not committed). Two defects found and fixed there: the AMR "processed" field was
  mislabelled as a completion count, and the inject panel was clipped in the sidebar.

Decisions: D-009 (Playwright extra), D-012 (commit the built viewer).
Risks/debt: viewer has no mobile layout below 1280 px beyond the single-column fallback.
Next: step 16.
