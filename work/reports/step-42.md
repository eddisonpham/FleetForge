# STEP 42: Agent allocation: PASS

Delivered:
- Robots now work posts instead of parking. A plant gives every line a load cell and every
  plant two staging pickup cells and two pads, so four to six robots have four to six posts.
  `dispatch` matches each robot to the nearest post and every other controller works its own
  post and drops on its own pad.
- Fixed a real bug: the extra offload pads were in the blocked-cell set, so no robot could
  stand on a pad. The second pad of `plant_hub` and `plant_express` never worked at all.
- Jams are gone. `dispatch` takes turns on the shared infeed and staging queues, queues for six
  ticks at a busy station instead of wandering off, commits to a 25-tick detour around another
  post's platform, and sidesteps from a direction rotated by its agent index.

Evidence:
- `scripts/diagnose.py --controllers dispatch --ticks 400`: before the change 2 of 5-6 robots
  worked and 4 of 6 froze for 400 ticks; now all 11 plants deliver 15 boxes (14 on
  `plant_express`), 0 frozen carriers, and blocked moves fell from 0-95 to 0-4.
- `work/alloc_probe.py --plant plant_express --ticks 400`: busy share 98% of robot ticks, six
  robots, picks 28 / 18 / 20 / 21 / 15 / 15.
- `pytest -p no:cacheprovider`: 568 passed, 0 failed (was 485). New: `tests/unit/test_allocation.py`,
  `tests/unit/test_staging_picks.py`, and T-CTL-8 in `tests/integration/test_liveness.py
  (every plant, both pads, determinism).
- `ruff check`, `ruff format --check`, `mypy`: clean. Viewer: `tsc` clean, 40 vitest passed,
  build and copy clean.
- Example runs: 13 runs, 305 products shipped, 233,358 credits net profit (was 310 / 239,192).

Decisions:
- D-055: posts, roster, second staging pickup, second pad, load cell per line, turn taking.
- B-019 closed: the controllers use the second pad now.
- Rejected after measuring: clock rotation of posts (lost 7 of 15 deliveries on
  `plant_express`) and relief robots that enter a busy post's cell (3 deliveries).

Research (the owner asked how other platforms keep a swarm busy):
- Market and auction task allocation: robots bid their travel cost and the best bid wins; the
  auction repeats "until no task is left or no robot is idle". The roster here is the same idea
  without communication: the static map gives each robot the same greedy match, so the crew is
  assigned once per episode instead of per tick. Sources: Springer "Market Approaches to the
  Multi-Robot Task Allocation Problem: a survey"; Emerald "Scheduling mobile robots" (SSI auction);
  "Dynamic task allocation based on auction in robotic mobile fulfilment system".
- Threshold and turn-based sharing: when tasks are scarcer than robots, allocation must decide
  who waits; a dynamic threshold keeps the queue moving instead of letting one robot take all
  (PMC "Task allocation in multi-robot system using resource sharing with dynamic threshold").
  Turn taking on the infeed and staging queues is that rule in integer form.
- Deadlock avoidance for AGVs in warehouses is a routing property, not a robot property: the
  layout and the right-of-way rules decide. That is why the fix is in the roster and in the
  route preference, plus a rotated sidestep. Source: Springer, "BDD-Based Deadlock Avoidance for
  Automated Guided Vehicles in Warehouse Logistics".
- Factorio's own agents idle when no job is available; the difference is that a robot there is
  never *blocked*, and a blocked robot retries a different job. The detour and the turn rules
  copy that.

Risks/debt:
- A spare crew of 0-2 robots (a plant with fewer posts than robots) waits on its bay for the
  whole shift by design, and a post owner can be idle when the infeed is empty: supply is about
  one box every eleven ticks and the floor cannot use more suppliers than that.
- `plant_express` delivers 14 instead of 15 per 400 ticks; its four pick cells share one narrow
  pocket.
- Not built yet (B-020): several claw stations, refinement machines and routed conveyor kinds.

Next: step 43: factory expansion, starting with the conveyor kinds, then a refinery, then a
second claw.
