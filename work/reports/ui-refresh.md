# Viewer refresh report (post step 22)

Requested changes: softer, brighter LEGO-style look; clearer organisation for first-time
users; paged tutorial panel; no version or technical chrome; preset demonstrations at
different complexity levels with different set dressing.

## Delivered

- New brick-yard theme: cream surfaces, pastel baseplates, chunky studded bricks, soft
  shadows, rounded panels, six scene palettes (sunny, harbour, mint, coral, twilight, lemon).
- Six demo cards: First Shift, Belt Blues, Claw Drill, Robot Downtime, Peak Week, Recovery Run.
  Each starts a real session with its own scenario, seed, controllers, speed and LEGO props.
- Seven-page tutorial modal with dots, back/next, keyboard arrows, scrollable pages, opens on
  first visit and from **How to play**.
- Reorganised layout: demo strip, stage, controls, setup with **Fine-tune**, robots, scoreboard,
  timeline/event log, injection, replay.
- Removed `v0.1`, seeds, observation level, backend name and raw action grids from the chrome;
  technical options live under Fine-tune.
- Friendly labels for scenarios, tiers, controllers, events, box states and metrics; info
  toasts are no longer red.
- Fixed box colours so boxes cannot disappear against matching pads; 3D props no longer clip
  at the canvas edge; robots panel fits all three compact cards.

## Evidence

- `npx tsc --noEmit` — clean
- `npx vitest run` — 17 passed (keyboard, state, tutorial pagination, demo presets)
- `npm run build` — 518 kB JS, 20 kB CSS
- `uv run pytest tests/e2e -q` — 1 passed (tutorial paging, demo cards, injection, control,
  save, replay, verify, counterfactual)
- Visual review: work/screenshots/{overview,live,tutorial,tutorial-page,theme-coral}.png

## Limitations

- `docs/10` still describes the original dark layout; D-014 records the deviation.
- The native C++ core is still not implemented (D-015 records that the toolchain is now known
  to work, superseding D-011's environment reason).
