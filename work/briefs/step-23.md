# Step 23 brief: data-driven layouts and path-based belt transport

## Goal

Replace the single hard-coded `default_workflow` floor with a validated layout document that describes
the conveyor network as ordered cell paths, so a scenario (or a user-built layout) can place belts,
stations, obstacles and agent starts. `default_workflow` must reproduce the current cells exactly and
every existing golden hash must stay unchanged.

## Specs

- docs/04 sections 1, 2, 5, 7 (space, layout, belts, invariants)
- docs/05 sections 3, 4 (masks and observation fields that read cells)
- docs/09 section 6 (scenario schema and overrides)
- docs/07 section 3 (scenario hash: layout name is already part of it)

## Design

1. `scenario/layouts.py` (new): frozen model `LayoutSpec` with `grid`, `infeed_buffer`,
   `infeed_pick`, `belt_load`, `belts: list[BeltSpec]` (`id`, `path: list[(x, y)]`, `receives_from`),
   `claw_base`, `claw_pick`, `staging`, `staging_pick`, `shelf_drop`, `shelf`, `obstacles`,
   `amr_starts`. Built-in registry: `default_workflow` only, built from the same constants used today.
2. `world/build.py`: build belts from the spec, `World.belts: list[Belt]` in flow order; keep
   `belt_a`/`belt_b` as read-only properties for compatibility with existing tests and observations.
3. `dynamics/belts.py`: `update_belt` advances along `path` slots; handoff follows `receives_from`;
   update in reverse flow order so a freed downstream slot is usable (today: B then A).
4. Masks, AMR resolution, claw pick, observations and controllers read cells from `layout`, never
   from hard-coded coordinates. Observation lengths stay 34/28 with `belt_a_count`/`belt_b_count`
   mapped to belt index 0/1.
5. Validation: path cells contiguous (4-neighbour), inside the grid, no overlaps between elements,
   every station reachable, `belts` non-empty, each belt at most five slots (v1).
6. Canonical/hash: layout id string only, so the default scenario hash is unchanged.

## Tests first

- `tests/unit/test_layouts.py`: default spec cells equal docs/04 table; contiguity/overlap validation
  errors carry field paths; a two-belt chain and an L-shaped path build correctly.
- `tests/unit/test_belts.py`: L-shaped path advances, handoff at the configured end, front-to-back train.
- `tests/golden/`: all 14 traces reproduce (no file edits).
- `tests/unit/test_tick.py`, `tests/unit/test_masks.py`, `tests/unit/test_observation.py`: unchanged
  behaviour for `default_workflow`.
- `tests/integration/test_server.py`: scenario detail exposes the layout spec; payload hash unchanged.

## Gate

`make check`, `uv run pytest`, golden reproduction, `work/check_envs.py`, `work/walkthrough.py`.
No viewer or API change is allowed to alter the default hashes.

## Follow-ups (not this step)

- Step 24: accept a validated layout document from the API/CLI and run it.
- Step 25: builder UI to place cells/agents on a grid and start a session from the result.
- Step 26: variable AMR/claw counts and dynamic agent lists (PettingZoo, observations, rewards).
- Step 27: complex example runs and a full blackbox pass on the new layouts.
