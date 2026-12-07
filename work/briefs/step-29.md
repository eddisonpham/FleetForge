# Step 29 brief: Performance and simplification

## Research
- FastAPI (installed) uses Pydantic v2 response models compiled in Rust; docs discourage swapping in
  orjson-class libraries, and published gains are single-digit on large payloads.
- `functools.cached_property` requires an instance `__dict__`; `LayoutSpec` is `slots=True`, so the
  cache has to be a field set in `__post_init__`.
- Knip and vulture found only a small set of unused viewer helpers; Python dead code was clean.

## Changes
- `LayoutSpec._blocked` precomputed in `__post_init__`; `standable` is bounds + set lookup.
- `agent_names` cached; `masks()` builds in order without a second pass.
- `beltPaths(layout)` accessor for viewer geometry; renderer and box placement use it.
- Remove unused `prepareLayout`/`isStandable`/`inGrid`.
- Recorder rebuilds an episode folder missing `layout.json`; validators report it clearly.

## Gate
`fleetforge bench`, `uv run pytest`, `ruff`, `ruff format --check`, `mypy`, `npx tsc --noEmit`,
`npx vitest run`, build + copy, four browser scripts, `fleetforge demo`.
