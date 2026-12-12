# Step 41: hostile-user hardening and wider factory floors

Result: PASS WITH DEVIATIONS. The guardrails are delivered and verified. The Factorio-style
machines (several claw stations, refinement machines, routed conveyor kinds) are not delivered;
see B-020 for the reason and the order to build them.

## Delivered
- The server answers every bad command instead of dropping the socket. Save pauses the run and
  writes once; a second save returns the same episode. Play and step at the horizon reply
  `finished` with a reason (D-053).
- The viewer disables every control the session cannot honour, asks before a new run replaces an
  old one, clamps the inject form, and no longer breaks when a replay has a different fleet than
  the live session (D-054).
- A second offload pad per layout, two new plants (`plant_hub`, `plant_express`) with 3 and 4
  supply lanes and 6 robots, and four new example runs. Thirteen runs in total: measured profit
  171,115 -> 239,192 credits, shipments 222 -> 310 (D-052).

## Evidence
- `work/torture_api.py` (before: `work/torture-before.log`; after: `work/torture-api-after.log`):
  - before: `speed is text`, `inject duration is text` and `malformed JSON` dropped the socket;
    `save while playing` saved at tick 16 and the session ran on to 600; step and play past the
    horizon were silent; 21 saves made more than one folder.
  - after: every one of those cases replied `error`; `save while playing` left
    `running: false` at tick 6; step and play past the horizon returned `error`; 21 saves
    returned one episode id.
- `work/torture_ui.py` (before: `work/torture-ui.log`; after: `work/torture-ui-after.log`):
  - before: every control was enabled with no session; a double click created 2 sessions; the
    replay of a 2-robot run inside a 6-robot session threw
    `TypeError: Cannot read properties of undefined (reading 'carrying')`; the page was 438 px
    wide at 390 px.
  - after: 8 of 8 controls disabled with no session; 1 session on a double click; save paused
    the run and disabled itself; no TypeError; document width 390 px at 390 px.
- `uv run pytest -p no:cacheprovider`: `485 passed, 1 warning in 62.54s`.
- `uv run ruff check src tests scripts`: all checks passed. `ruff format --check`: 122 files
  already formatted. `uv run mypy`: no issues in 85 source files.
- `cd frontend && npx tsc --noEmit`: exit 0. `npx vitest run`: 8 files, 40 tests passed.
- `work/examples_check2.py`: 13 runs, profit 13,268 / 19,601 / 14,084 / 21,490 / 20,564 / 23,356
  / 23,080 / 19,136 / 17,831 / 20,449 / 15,003 / 14,794 / 16,536 credits; 310 products shipped.

## Decisions
- D-052: offload pads.
- D-053: server guardrails.
- D-054: viewer guardrails.

## Risks and debt
- B-020: several claw stations, refinement machines and routed conveyor kinds are not built.
  They need a new world model (a claw is an agent with fixed-length observations), not a layout
  option.
- B-019: the scripted controllers use the primary offload pad only.
- B-016 to B-018: session lifetime after a crash, the inject severity band, toast stacking.
