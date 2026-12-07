# Step 27 brief: More entities and more example systems

## Goal
Place physical objects on the floor and add more example runs with distinct conveyor systems.

## Design
- `LayoutSpec.props`: `(kind, cell)` pairs, kinds pallet/bin/charger/barrier, all blocked, validated
  (known kind, in grid, no overlap), serialized in the layout document and the layout id.
- Builder: four new tools, props in the draft and in `draftToLayout`; default floor carries six props.
- Renderer: distinct geometry per prop kind.
- Three new plants (`plant_serpentine`, `plant_dock`, `plant_switchback`) and three new runs
  (`night-crew`, `dock-rush`, `corner-jam`), nine total.
- Two lines stay the cap (D-025/B-005).

## Tests
Prop serialization/validation unit tests, plant distinctness with props, builder default props,
nine-demo showcase assertions, browser examples walkthrough, e2e drawer count.

## Gate
`uv run pytest`, `ruff`, `ruff format --check`, `mypy`, `npx tsc --noEmit`, `npx vitest run`,
build + copy, `work/examples_check.py`, `work/builder_check.py`, `work/walkthrough.py`,
`work/check_envs.py`.
