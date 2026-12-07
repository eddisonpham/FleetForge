# Step 26 brief: Six simulated example plants

## Goal
Make each example run a different simulated plant (turning conveyors, more robots), not one floor
re-dressed, and let a built-in plant id be requested by the viewer.

## Design
- `scenario/plants.py`: six validated layouts (7-10 belt cells across two lines, corners, 2-4 AMRs).
- `SessionRequest.layout` accepts a built-in id string or a client document.
- Example presets carry `layout`; `startSession` sends it and the scene rebuilds on `hello.layout`.
- Builder default floor becomes an L-shaped two-line plant with three AMRs.
- Two lines stay the cap (D-025); a third line is B-005.

## Tests
`tests/unit/test_plants.py` (valid, distinct, turning, fleets {2,3,4}), examples browser walkthrough
`work/examples_check.py`, updated builder/e2e expectations.

## Gate
`uv run pytest`, `ruff check src tests`, `ruff format --check src tests`, `mypy`, `npx tsc --noEmit`,
`npx vitest run`, build + copy, `work/examples_check.py`, `work/builder_check.py`,
`work/walkthrough.py`, `work/check_envs.py`.
