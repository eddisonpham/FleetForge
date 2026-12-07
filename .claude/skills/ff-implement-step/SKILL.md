---
name: ff-implement-step
description: Use while implementing a FleetForge step. Enforces test-first increments, small modules, integer-only deterministic code, third-party API verification, and commit discipline.
---

# ff-implement-step: IMPLEMENT

For C++ and C work under `native/`, also follow skill `ff-native-core`; the rules below apply to the Python parts and to test discipline everywhere.

## Loop per increment

1. Write the failing test for the next piece of behavior (use the test ID from the brief).
2. Run it and confirm it fails for the right reason.
3. Write the smallest production code that makes it pass.
4. Run the new test, then `make test-fast`.
5. Run `make check`. Fix lint, format and type errors immediately.
6. Move to the next increment. Do not accumulate unrun code.

## Code rules (from CLAUDE.md invariants)

- Core packages (`world`, `dynamics`, `disruptions`, `observation`, `sim`, `rng`): integers only. Use floor division for ratios and permille arithmetic: multiply first, divide last. No `float`, no true division, no `random`, no `time`, no `set` iteration, no relying on dict order for anything that is hashed or iterated across ticks (use sorted keys or lists).
- Randomness only through `rng.draw` with a stream, keys and the right master seed (docs/07 section 2).
- State mutation only inside `dynamics` (and the event refresh in `disruptions`). Observation builders and controllers never mutate state.
- Type hints on all functions in `src/`. Docstrings state units (ticks, permille, cells).
- Modules under 400 lines, functions that do one thing. If a function needs a comment to explain what a block does, extract the block.
- No dead code, no commented-out code, no TODO without a backlog id.
- Domain errors derive from `FleetForgeError`; scenarios raise `ScenarioError` with the failing field path.
- Names follow the specs exactly (counters, fields, event types). Do not rename for taste.

## Verifying third-party APIs (invariant T3)

Never code against a remembered signature. For each library, before first use:

- Print the installed version with `uv run python -c "import <pkg>; print(<pkg>.__version__)"`.
- Read the real signature with `uv run python -c "import inspect, <pkg>; print(inspect.signature(<pkg>.<callable>))"` or `uv run python -m pydoc <pkg>.<name>`.
- For PettingZoo, run its own API test early against a stub environment to learn the exact return conventions of the installed version.
- For pyarrow, write and read a tiny table with list and bool columns in a scratch script to confirm dtypes round-trip.
- For FastAPI WebSockets, confirm the test client's WebSocket API in the installed version.

Record anything surprising in `work/DECISIONS.md`.

## Commit discipline

- Commit only when the step's gate is green (the REPORT phase commits). Intermediate commits are allowed when green and prefixed `step NN wip:`; squash them into one `step NN: <title>` commit at the end if the history is untidy.
- Never commit generated output (`runs/`, `dist/`, caches).

## When stuck

Apply CLAUDE.md section 4 (failure protocol). Do not widen scope to escape a problem.

## Anti-patterns

- Writing a large module and then testing it.
- Using a mock where the real simulator works.
- "Fixing" a failing contract test by editing its expected value without proving the spec says so.
- Adding a helper "for later".
