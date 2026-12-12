# Step 38: A second supply lane in the floor builder

Result: **PASS**

## Delivered

- Two new builder tools, `Infeed pick 2` and `Belt load 2`, form one optional second supply lane,
  so a hand-built floor can keep more AMRs busy.
- The builder document now sends `cells.infeed_picks` (primary plus extra) and `cells.belt_loads`
  (one per loaded line), which the server already accepted.
- The builder mirrors the server rules: `belt_load_2` must touch the entry of conveyor 2,
  `infeed_pick_2` must touch the infeed buffer, and both halves must be painted together.

## Evidence

```
$ cd frontend && npx tsc --noEmit && npx vitest run
 ✓ tests/builder.test.ts (7 tests)
 ✓ tests/layout.test.ts (5 tests)
 Test Files  7 passed (7)
      Tests  31 passed (31)
```

- New frontend tests: the lane pair reaches the document (`infeed_picks [[2,5],[1,6]]`,
  `belt_loads [[3,5],[6,9]]`), a lone half is rejected, and a misplaced load cell is reported.
- Python: `test_builder_document_with_two_supply_lanes` parses the same document into
  `pick_cells == ((2, 5), (1, 4))`, `belt_loads == ((3, 5), (6, 9))`, `load_index((6, 9)) == 1`;
  `test_two_lanes_need_two_pickups` shows the server rejects a lone second load cell.
- `uv run pytest -p no:cacheprovider` 422 passed; `ruff`, `mypy` clean; `npm run build` and
  `scripts/copy_frontend.py` clean.

## Decisions

- D-038: builder second lane, its placement rules and the payload keys.

## Risks and debt

- The builder UI was **not** opened in a browser. The tool strip now has 25 buttons and the two new
  ones sit next to the existing pair; the strip scrolls (`flex: none` from D-032), but nobody has
  looked at it.
- One extra lane only; a third lane still needs a layout document written by hand.

## Next

Backlog: B-012 (third lane tool), or the native rule port (steps 39+).
