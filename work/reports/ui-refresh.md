# Viewer refresh report (post step 22)

Requested changes: a clean, production-ready interface with a subtle block-inspired look; clear
first-time organisation; paged guide; no version or technical chrome; example runs at different
complexity levels; no overlapping panels; blackbox coverage of the UI and API.

## Delivered

- Clean light theme: white surfaces, neutral borders, single blue accent, subtle shadows,
  no chunky or toy styling. The 3D floor keeps soft block geometry and six scene palettes.
- Six example runs: Nominal baseline, Conveyor faults, Claw faults, AMR outage and demand,
  Severe shift, Recovery drill; shown in a slide-over drawer so the floor, metrics and log own
  the screen. Each starts a real session with its own scenario, seed, controllers and speed.
- Each run also has its own plant environment around the fixed working floor: fenced yard with
  trailers, harbour quay with containers and crane, workshop with catwalk and racks, loading
  dock with roller doors, rail spur with wagons and silos, or tank depot with office. AMR design
  (flatbed, tugger, forklift) and claw mount (gantry, jib, pillar) change with the environment.
  These are visual-only as the world spec fixes the simulation layout (D-016).
- Seven-page **Quick start** guide with dots, back/next, arrow keys, scrolling and first-visit
  auto-open; reopen from **Guide**.
- Layout: example runs, stage, run controls, session setup (Advanced disclosure), agents,
  metrics, event log, injection, replay. No version, seed, backend or raw action chrome.
- Professional labels throughout (scenarios, tiers, controllers, events, counters).
- Fixed the reported overlap by replacing the constrained rail grid with a flex column and
  scroll container; panels no longer overlap at 1600x1000 or below.
- Box colours adjusted so boxes remain visible on matching pads; props no longer clip at the
  canvas edge.

## Evidence

- `npx tsc --noEmit` clean; `npx vitest run` 17 passed; `npm run build` succeeded.
- `uv run pytest` 264 passed, including:
  - `tests/e2e/test_viewer.py` full browser journey;
  - `tests/e2e/test_viewer_layout.py` geometry check for rail panels, agent cards, metrics
    count and replay panel, plus console error capture;
  - `tests/integration/test_api_walkthrough.py` blackbox walkthrough of health, all ten
    scenarios, session creation, socket commands, human control, injection, save, episode
    detail/frames/validate/replay/counterfactual and error paths.
- `ruff`, `ruff format --check` and `mypy` clean.
- Visual review: `work/screenshots/{overview,live,tutorial}.png`.

## Limitations

- `docs/10` still describes the original dark layout; D-014 records the deviation.
- The native C++ core is not implemented yet (D-015 records the working toolchain).
