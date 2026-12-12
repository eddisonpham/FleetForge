STEP 34: Split the layout model, validation and payload: PASS
Delivered:
- `scenario/layouts.py` was 512 lines, over the 400-line rule in `CLAUDE.md`. It is now three
  modules: the model and registry (189 lines), validation (225 lines) and the dictionary payload
  plus registry helpers (150 lines).
- Import sites did not change: `layouts.py` re-exports every public name, so the API, plants,
  sessions and tests still import from one place.

Evidence:
- `uv run pytest -q -p no:cacheprovider tests/unit/test_layouts.py tests/unit/test_world.py
  tests/integration/test_api_walkthrough.py` passes.
- `uv run ruff check` and `ruff format --check` clean (111 files); `uv run mypy` clean (77 files).
- No behavior change: no golden trace moved, no test edited.

Decisions: none (mechanical split; no rule changed).

Risks/debt:
- `layout_validation.py` receives the layout type only for type checking, so a runtime type error
  in validation would surface as an `AttributeError`, not a type error.

Next: step 35: native C++20 core (steps 16 to 21 of docs/11), starting with the engine contract and
the equivalence harness. The second-claw idea is out of scope (docs/01 section 3).
