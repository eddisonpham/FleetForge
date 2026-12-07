STEP 30: robot liveness and builder prop placement: PASS
Delivered:   AMRs now complete the box chain on all nine plants (51 deliveries per 600 ticks,
             up from 0-2) with no deadlocks; every builder tool is reachable and pallets, bins,
             chargers and barriers place and erase correctly; examples run the new dispatch
             planner.
Evidence:    scripts/diagnose.py before: 0-2 deliveries, all AMRs waiting 360-390 ticks;
             after: 51 deliveries, 0 blocked moves, 0 stuck carriers on every plant.
             uv run pytest: 320 passed in 45.68s (31 new liveness tests), 14 goldens unchanged.
             ruff, ruff format, mypy clean; tsc clean; vitest 24 passed.
             work/builder_props_check.py: 22 tools reachable, four props placed, erase clears.
             work/examples_check.py 66/66; work/walkthrough.py 18/18; no console errors.
Decisions:   D-031 layout-derived goal cells plus the dispatch controller and deadlock breaker;
             D-032 builder tool strip may not shrink its buttons.
Risks/debt:  B-007 greedy_nearest and recovery_aware still deadlock and are golden-pinned;
             B-008 four of six AMRs park because a plant has one work cell, fixed by B-005.
Next:        step 31: three or more independent conveyor lines.
