STEP 23: data-driven layouts and path-based belt transport: PASS

Delivered:
- The floor is now a `LayoutSpec` document (grid, stations, belt paths, obstacles, AMR starts) that
  the world carries; rules, masks, observations, invariants, controller maps and the server payload
  read cells and slot counts from it. `default_workflow` is generated from the same constants, so
  nothing observable changed.
- Belts are ordered cell paths: slot 0 is the entry cell, the last slot is the exit cell, and the
  hand-off follows `receives_from`. A path may turn a corner; transport follows it. A layout is
  validated (in-grid, contiguous, no overlaps, load cell next to the entry, standable AMR starts,
  one or two lines, 1..5 cells per line) with explicit field paths.
- The scenario detail and session hello payloads now expose `layout.id`, `belts` (id, path,
  receives_from) and `amr_starts`, alongside the unchanged `cells` and `constants` maps the viewer
  already used.

Evidence:
- `uv run pytest` — 275 passed in 42.70s. New `tests/unit/test_layouts.py` (9 tests) covers the
  default spec, validation failures, an L-shaped layout, corner transport and hand-off, and the
  payload.
- Goldens: `tests/unit/test_golden.py` passes with all 14 committed traces unchanged; scenario
  hashes and state hashes are byte-identical because the layout is not part of canonical state.
- `uv run ruff check`, `ruff format --check`, `uv run mypy` — clean (73 source files).
- Live blackbox: `work/walkthrough.py` 18/18 (guide, drawer, demo run, scenario switch, injection,
  takeover, save, replay verify, counterfactual, 1024 and 1680 widths, no console errors) and
  `work/check_envs.py` 6/6 distinct canvases, both against the restarted server. The API now reports
  `belts: [('belt_a', 5, None), ('belt_b', 5, 'belt_a')]` and `starts: [[2, 7], [16, 7]]`.

Decisions: D-018 (layout document, path transport, default unchanged), D-019 (one or two lines and
five slots per line remain v1 limits, enforced by validation).

Risks/debt:
- `recording/validators.py` still checks trajectories against the default layout's standable cells;
  when a second layout ships, validators must take the layout from the episode manifest (step 24).
- Only one built-in layout exists so far; custom layout input is step 24 and the builder is step 25.
- `World.belt_a`/`belt_b` remain the two state fields; a third line needs the state/observation
  widening planned for step 26.

Next: STEP 24: accept a validated custom layout document through the API and CLI, record its id in
the manifest, and make validators layout-aware.
