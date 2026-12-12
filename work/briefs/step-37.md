# Step brief: Step 37: Fault any conveyor line

## Goal
A generated, scripted or human event can slow or jam any conveyor line in the chain, not only the
first and last line. The default two-line layout keeps its current event ids, so existing golden
traces stay valid.

## Why this is not a small edit
`Event.target` is an index into the fixed `TARGET_NAMES` tuple (7 names: `belt_a`, `belt_b`,
`claw`, `amr_0`, `amr_1`, `demand`, `sensor`). Recorders write `target` as a **name**, validators
read it back, replay rebuilds it, and the viewer prints it. A third line has no name today.

## Proposed design (needs a decision entry before code)
1. Keep indices 0..6 for a two-line layout by making the index space layout-dependent:
   lines `0..n-1`, claw `n`, amr_j `n+1+j`, demand `n+1+m`, sensor `n+2+m`.
   For `n=2, m=2` this is exactly today's 0..6, so the default layout and its goldens do not move.
2. Give lines names `belt_0..belt_{n-1}` and keep `belt_a`/`belt_b` as aliases for line 0 and the
   last line, so scenario files and the `recovery_scripted` preset keep working.
3. Resolve `target` (int) to a name with a layout-aware function used by `Event.as_row`, the
   recorder, the validators and replay reconstruct; `STAGE_ROOT_BY_TARGET` becomes a function.
4. `EVENT_ELIGIBLE_TARGETS` becomes `eligible_targets(type_index, belts, amrs)`; conveyor types
   return every line, claw returns the claw index, `amr_unavailable` returns the AMR indices.
5. Injection accepts `belt_0`..`belt_{n-1}` and the two aliases, and rejects a line index that the
   session's layout does not have.
6. The viewer prints the line name from the event row and the layout's belt count.

## Tests to write first
- Eligibility per type and belt count, including one line, two lines and four lines.
- Target index round trip: name to index to name for every line and every agent.
- Default layout schedule is byte-identical to today (goldens unchanged).
- A human injection on line 2 of a three-line plant slows only line 2.
- V10 stays true for a four-line episode.

## Gate
- `uv run pytest -q -p no:cacheprovider` passes; golden check passes with **no** regeneration; if a
  golden does move, stop and find the ordering or draw-count change that caused it.
- `uv run ruff check`, `ruff format --check`, `uv run mypy` clean.
- `cd frontend && npx vitest run && npx tsc --noEmit` clean.
- `scripts/diagnose.py` still reports 0 frozen carriers on every plant.

## Fallback
If the layout-dependent index space cannot be matched without a golden change, keep the fault
targets at the two chain ends and close the item as out of scope for 0.1 with the reason written
in `work/DECISIONS.md`.
