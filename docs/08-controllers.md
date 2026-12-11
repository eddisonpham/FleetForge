# 08. Controllers

Controllers decide actions for agents. They are baselines and tools, not learning code. Learning arrives in later releases (docs/13).

## 1. Contract

- A controller is created per agent by a factory in the registry (`controllers/registry`), from an id string such as `fixed_roles`.
- It receives, at episode start, the agent id, the static map (the scenario's layout and the cell coordinates in docs/04), and the controller seed. At each tick it receives only the decoded observation vector and the action mask for its agent, and returns an action code.
- It never receives or imports world state (invariant P1). It may keep private memory between ticks (for example the last known value of a remote field) but it must be reset at episode start and must be a pure function of its inputs and seed.
- It must always return an action that is true in the mask (NOOP is always true). Controllers do not rely on the simulator's sanitizing.
- Every controller declares its action source tag: `scripted`, `heuristic`, `random` (the registry maps each id to one tag; `human` is the tag for the human controller).

| Id | Source tag |
| --- | --- |
| idle | scripted |
| random_valid | random |
| dispatch | heuristic |
| fixed_roles | scripted |
| greedy_nearest | heuristic |
| recovery_aware | heuristic |
| human | human |

Assignment: the CLI, scenario and server accept either one controller id for all agents, or a per-agent mapping. Default: `fixed_roles` for all agents.

## 2. Static map and pathfinding (shared by the navigating controllers)

- Navigation uses the static map from docs/04 section 2: standable cells only. Other AMRs are ignored by the planner and handled by mask checks.
- Goal cells come from the scenario layout, never from a constant: one infeed pickup and one belt load cell per supply lane, staging pick and shelf drop are read from the `LayoutSpec` of the episode (docs/04 section 2). The static map exposes each goal name (`infeed_pick_k`, `belt_load_k`, `staging_pick`, `shelf_drop`) with both its cell and its distance field, so every layout works without controller changes.
- For each goal, compute once a distance field with breadth-first search from the goal over standable cells, using 4-neighbors. Cache it for the episode.
- **Next move:** from the current cell, list the neighbor moves in the fixed order UP, DOWN, LEFT, RIGHT whose distance is exactly the current distance minus 1. Return the first one whose mask is true. If none are true, return NOOP.
- If the current distance field value is unreachable, return NOOP (not expected on the default layout).
- **Stall breaking.** A carrier whose drop action is masked (belt slot full, shelf drop occupied) and an empty AMR whose only approach is masked would otherwise hold its cell forever; on every plant those cells sit on the single approach to a station. After three consecutive ticks without a move the AMR takes the first mask-true move in UP, DOWN, LEFT, RIGHT order and resumes its normal plan. Standing on a pickup cell waiting for stock is not a stall and never triggers a sidestep. `dispatch` uses its own three-tick counter with the same move order.
- **Supply lanes.** A supply lane is one infeed pickup cell plus the conveyor load cell it feeds. A layout declares `lanes + 1` working AMRs: AMR `k < lanes` owns lane `k` (pickup `infeed_pick_k`, drop `belt_load_k`) and AMR `lanes` owns the staging side (staging pickup to shelf drop). Any further AMR holds its start cell, because the staging pickup and shelf drop form a single corridor and are one job; an AMR already carrying a box still delivers it.

## 3. Controllers

### idle
Always NOOP. Used for tests and to watch disruptions without any control.

### random_valid
Chooses uniformly among the actions whose mask is true, using the keyed draw (stream `ctrl`, keys = (agent index, tick), master seed = the controller seed): the index is the draw modulo the number of valid actions, over the valid actions in ascending code order. Never uses global randomness.

### dispatch
Role-based planning for the multi-AMR plants, with deadlock breaking.
- **Roles by agent index.** AMR `k < lanes` supplies lane `k` (its infeed pickup to its belt load cell) and the next AMR takes (staging pick to shelf drop). Every other AMR is parked at its start cell and never leaves it: each lane has one owner and the take side is a single corridor, so a larger crew would only block the working cells. Parked AMRs still deliver a box if one is ever handed to them.
- **Pickup ownership.** An AMR picks only at the pickup cell of its own role, so a parked or transiting AMR can never take a supplier's box and jam the infeed.
- **Drop goal from the carried code.** Carrying code 1 goes to belt load, code 2 to shelf drop, so a role change mid-episode cannot strand a box.
- **Deadlock breaking.** If the planned move is masked out for three consecutive ticks, the AMR takes the first mask-true move in UP, DOWN, LEFT, RIGHT order. A carrier waiting for a full belt slot or an occupied shelf drop therefore frees the cell instead of occupying it forever, and returns when the slot opens. An empty AMR already standing on its pickup cell waits without moving.
- The claw behaves as in fixed_roles.

### fixed_roles
A scripted line with one supplier per lane and one taker; AMRs above that hold their start cell (see supply lanes in section 2).
- **Supplier k.** If not carrying: if the mask allows PICK, PICK; otherwise move toward its lane's infeed pickup cell. If carrying an unprocessed box: if the mask allows DROP, DROP; otherwise move toward its lane's belt load cell.
- **Taker.** If not carrying: if the mask allows PICK, PICK; otherwise move toward the staging pick cell. If carrying a processed box: if the mask allows DROP, DROP; otherwise move toward the shelf drop cell.
- **claw_0.** If the mask allows PICK, PICK; otherwise if the mask allows RELEASE, RELEASE; otherwise NOOP.
- If an AMR is already at its goal cell and no move is needed, return NOOP.

### greedy_nearest
One supplier per lane plus a taker, choosing its pickup by remembered stock and distance; the claw behaves as in fixed_roles.
- **Not carrying.** If the mask allows PICK, PICK. Otherwise rank its candidates, using remembered counts (infeed_count and staging_count; a missing value -1 keeps the last known value, initially 0). A supplier's candidates are its lane pickup and staging; the taker's only candidate is staging. Candidates are ranked by stock first (a remembered count above zero), then by the smaller Manhattan distance, with ties going to staging. If the peer AMR is not carrying and is nearer to the chosen goal, take the other candidate. Then take the next move toward the chosen goal.
- **Carrying.** Carrying code 1 (unprocessed) goes to the AMR's lane load cell (the nearest load cell for a spare carrier) and DROPs when the mask allows; code 2 (processed) goes to the shelf drop cell and DROPs when the mask allows.

### recovery_aware
Like greedy_nearest, with these differences:
- Pickup choice uses a pressure score instead of distance: score(infeed pickup) = 4 * infeed_count - distance; score(staging) = 12 * staging_count - distance (remembered counts as above). The highest score wins; ties go to staging. Every candidate is scored, so an idle crew splits by distance instead of queueing at one pickup.
- At observation level 0, if the peer's oracle flag shows it unavailable, the peer is ignored in the "peer is nearer" rule.
- If the AMR itself is unavailable (own_unavailable = 1) it returns NOOP.
- The claw behaves as in fixed_roles.

### human
Returns the pending action supplied from outside (the viewer or an API call) for the agent, or NOOP if none (or, in the server's wait mode, the session pauses until one is supplied; docs/09 section 7). Never random, never reads the world.

## 4. Quality bar (tested in docs/12)

- Every controller returns only mask-true actions over full episodes on every preset.
- Controllers are deterministic: same inputs and seed give the same actions.
- On the `nominal` preset with seeds 0..9, `fixed_roles` and `greedy_nearest` each deliver at least 80% of arrived boxes on average; the 80% bar exposes bugs, it is not a performance target. `recovery_aware` must deliver at least as many boxes as `idle`, which delivers none.
- Liveness: on every built-in plant layout, `dispatch` delivers at least one box per ten ticks over 300 ticks and no AMR spends 120 consecutive ticks holding a box without acting. A plant that delivers nothing while every conservation check passes is a bug, not a hard scenario.
- Ranking claims between controllers are not tested; the MVP only guarantees that they work.
