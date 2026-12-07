# Step 25 brief: Variable fleet size (2-4 AMRs)

## Goal
Let a layout and the builder start more AMRs, without changing the default run's bytes, observation
layouts, controller indices or goldens.

## Spec sections
docs/04 (AMR starts), docs/05 (agents, observations, masks, rewards), docs/07 (privileged vector,
recording), docs/09 (server payloads, PettingZoo), D-018, D-019.

## Design
- `MAX_AMR_COUNT = 4`; layout accepts 2..4 starts; `agent_names(count)` is the single agent list.
- Privileged vector: 53 base fields + 4 integers per extra AMR appended after `active_event_count`.
- Observation layouts unchanged: AMRs 0/1 peer each other; extra AMRs peer AMR 0; claw sees 0/1.
- Claw stays one (D-023): the plant has one hand-off; B-004 tracks a second claw.

## Tests
Four-AMR determinism and 61-integer state (`tests/unit/test_fleet.py`); server hello/replay/validate
on a four-AMR layout (`tests/integration/test_server.py`); builder validation and 16-tool palette;
browser walkthrough in `work/builder_check.py`.

## Gate
`uv run pytest`, `ruff check src tests`, `ruff format --check src tests`, `mypy`, `npx tsc --noEmit`,
`npx vitest run`, build + copy, `work/walkthrough.py`, `work/builder_check.py`, `work/check_envs.py`.
