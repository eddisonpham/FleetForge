STEP 40: Profitable recipes, episode index and per-recipe viewer: PASS
Delivered:
- The assembler builds the most valuable pair in its buffer, and the product mix per recipe
  appears in `summary.json`, in every live frame and in the viewer legend.
- Nine example runs: total net profit 139,821 -> 171,115 credits and shipments 197 -> 222; every
  shift now ends with 0 products on the shelf.
- `runs/.index.sqlite` indexes every episode (list, history and comparisons), `GET /api/examples`
  serves the nine runs with their measured profit, and the viewer colours each recipe and counts
  it live.
Evidence:
- `uv run pytest -p no:cacheprovider`: 458 collected, exit 0, no failures; all 14 goldens were
  regenerated with `scripts/make_goldens.py --force` (the pair choice changes the state hash).
- `uv run ruff check src tests scripts`: All checks passed. `ruff format --check`: clean.
  `uv run mypy`: Success, 85 source files.
- `cd frontend && npx tsc --noEmit` clean; `npx vitest run`: 33 passed; `npm run build` and
  `scripts/copy_frontend.py`: bundle rebuilt and copied.
- `uv run python work/profit_probe.py` (nine example runs, 600 ticks): profit 13,268 / 19,601 /
  14,084 / 21,490 / 20,564 / 23,356 / 23,080 / 19,136 / 16,536 = 171,115 total, shipments 222.
- `uv run python work/plant_probe.py`: every plant ships all 25 products (shelf 0 at tick 600);
  before D-048 the same probe shipped 21-22 and left 3-4 on the shelf.
- `uv run python work/swarm/master.py --timeout 600`: 107 passed, 0 failed, 0 skipped of 107 in
  314 s. The first run failed 10 browser cases with a 500; the cause was `TemporaryDirectory`
  cleanup raising on a Parquet file handle on Windows, fixed in `server/examples.py`.
- `work/shot.py`: at T+0600 the panel reads products made 17, van shipped 17, net profit 13,268,
  revenue 17,000, cost 3,732; the legend reads crate 6, panel 5, bin 6; console errors [].
Decisions:
- D-047 most valuable pair, product mix per recipe (no state-vector change).
- D-048 van cycle 60 ticks and one reserved taker in dispatch; fleet size passed as configuration.
- D-049 SQLite index beside `runs/`, `/api/episodes` gains `scenario`, `sort`, `limit`.
- D-050 nine example runs on the server with a measured, cached profit.
- D-051 one colour per recipe, live legend, `box_materials` in live frames and replay maps.
Risks/debt:
- Same-material recipes (plank, ingot, shell) now almost never run, because a mixed pair always
  pays more: the legend shows 0 for them on a full shift. That is the requested behaviour, not a
  bug, but it makes those three products near dead content (B-015).
- The example profit is measured once per server process; a rule change needs a restart to show
  a new number.
- The native core still has no rules, so `auto` resolves to the Python backend.
Next: step 41: port the world rules into `native/src`, starting with the assembly and van steps.
