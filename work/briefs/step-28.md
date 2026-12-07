# Step 28 brief: Denser example runs

## Goal
More agents and more complex conveyor systems inside the example runs.

## Design
- Every plant: two five-cell lines (ten cells), each turning, distinct geometry.
- Example fleets 4-6 AMRs; layout cap 4 -> 6 (privileged tail already scales; state 53 + 4 per extra).
- Builder: six AMR-start tools; tutorial text reflects variable fleets and simulated example plants.
- Exactly two lines remains the cap (B-005).

## Tests
Six-AMR determinism (69 ints) and cap rejection at seven; plant geometry assertions (5+5 cells,
turning); updated e2e agent counts; browser examples walkthrough.

## Gate
`uv run pytest`, `ruff`, `ruff format --check`, `mypy`, `npx tsc --noEmit`, `npx vitest run`,
build + copy, `work/examples_check.py`, `work/builder_check.py`, `work/walkthrough.py`,
`work/check_envs.py`.
