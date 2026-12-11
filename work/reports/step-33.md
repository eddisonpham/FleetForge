STEP 33: Conveyor lines as a list, per-lane stations, scene modules: PASS
Delivered:
- Plants can run any number of chained conveyor lines; each line may own a load cell and an
  infeed pickup cell, so a plant with three lanes keeps four AMRs working instead of two.
- `plant_l_shape` and `plant_wide` now have three lines, three lanes and (for `plant_wide`) six
  AMRs; every controller keeps both plants flowing with no frozen carrier.
- The viewer renders every line and the 1,203-line renderer is now 350 lines of orchestration over
  `pieces.ts`, `floor.ts`, `stations.ts`, `site.ts` and `agents.ts`.

Evidence:
- `World.belts` replaces `belt_a`/`belt_b`; canonical state, snapshot, invariants, masks, rewards,
  claw, AMR drops, fault overlays, observations and the privileged vector all read the list.
- Privileged vector: fixed prefix + 7 integers per line + 4 per AMR. Default layout is 54 entries
  (was 53); a four-AMR layout is 62, a six-AMR layout is 70.
- `uv run pytest -p no:cacheprovider` -> 388 passed in 51.02 s (includes Playwright e2e).
- `scripts/diagnose.py --ticks 400`: `plant_l_shape` and `plant_wide` deliver 31 boxes with 0 frozen
  carriers for dispatch, fixed_roles, greedy_nearest and recovery_aware (34 blocked moves from lane
  contention); all nine plants and `default_workflow` still deliver 31 per 400 ticks.
- `npx tsc --noEmit` clean, `npx vitest run` 24 passed, `npm run build` + `scripts/copy_frontend.py`
  clean; e2e viewer tests pass against the new bundle.
- ruff check/format clean (109 files), mypy clean (75 source files).
- All 14 golden traces regenerated deliberately with `scripts/make_goldens.py --force`.

Decisions:
- D-035: belt state is a list; the two conveyor fault targets address the supply line (line 0) and
  the output line (last line); observations keep their lengths with belt-wide aggregates.

Risks/debt:
- Faults still address only the two ends of the chain; middle lines cannot be jammed on purpose.
- A crew larger than `lanes + 1` parks its extras (B-008 remains, partially).
- The floor builder still paints exactly two line tools; it emits a valid one-lane layout.

Next: step 34: sandbox environments with persisted manual and randomized fault injection.
