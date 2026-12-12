# Step 37: Fault any conveyor line

Result: **PASS**

## Delivered

- The event target space follows the layout: lines `0..n-1`, claw `n`, `amr_j` at `n+1+j`,
  demand `n+1+m`, sensor `n+2+m`. A plant with three or four lines can fault any line.
- Names stay positional: `belt_a` is line 0 and `belt_b` the last line, so a two-line floor keeps
  `belt_a, belt_b, claw, amr_0, amr_1, demand, sensor` and indices 0..6. Longer chains name their
  lines `belt_0..belt_{n-1}` and accept the two aliases.
- Eligibility, stage roots, injection, the recorder, V10, replay and the viewer all read the space
  from the layout; the viewer offers every line and every AMR of the running floor.

## Evidence

```
$ uv run pytest -p no:cacheprovider
422 passed, 1 warning in 49.93s
```

- Goldens: all 14 reproduce; **no golden was regenerated** (`tests/unit/test_golden.py` green).
- New tests in `tests/unit/test_targets.py`: two-line numbering unchanged, longer-chain indices,
  name round trips for 1/2/3/4-line spaces, aliases, stage roots, a human fault on line 2 of a
  three-line plant (`speeds == [1000, 1000, 500]`), an unknown line rejected, generated events
  inside the space, a scripted event on a missing line rejected.
- `uv run ruff check src tests scripts` clean; `ruff format --check` 116 files formatted;
  `mypy` 79 files clean; `npx tsc --noEmit` clean; `npx vitest run` 31 passed (6 new).
- `scripts/diagnose.py --ticks 200`: every plant reports 0 blocked moves and 0 frozen carriers.

## Decisions

- D-037: layout-dependent target space with positional names and aliases.

## Risks and debt

- A recorded two-line episode keeps its names; an episode recorded on a longer chain now writes
  `belt_0..`, which older tools that hard-code `belt_a`/`belt_b` would not read. The validators and
  the viewer read the space, so nothing in this tree does that.
- The oracle block stays 7 wide, so a fault on line 3 of a four-line plant has no oracle field.
- The rule that two AMRs may not be unavailable together applies only to two-AMR fleets.

## Next

Step 38: a second supply lane in the floor builder.
