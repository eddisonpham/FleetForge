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
| pibt | heuristic |
| human | human |

Assignment: the CLI, scenario and server accept either one controller id for all agents, or a per-agent mapping. Default: `fixed_roles` for all agents.

## 2. Static map and pathfinding (shared by the navigating controllers)

- Navigation uses the static map from docs/04 section 2: standable cells only. Other AMRs are ignored by the planner and handled by mask checks.
- Goal cells come from the scenario layout, never from a constant: one infeed pickup and one belt load cell per supply lane, staging pick and shelf drop are read from the `LayoutSpec` of the episode (docs/04 section 2). The static map exposes each goal name (`infeed_pick_k`, `belt_load_k`, `staging_pick`, `shelf_drop`) with both its cell and its distance field, so every layout works without controller changes.
- For each goal, compute once a distance field with breadth-first search from the goal over standable cells, using 4-neighbors. Cache it for the episode.
- **Next move:** from the current cell, list the neighbor moves in the fixed order UP, DOWN, LEFT, RIGHT whose distance is exactly the current distance minus 1. Return the first one whose mask is true. If none are true, return NOOP.
- If the current distance field value is unreachable, return NOOP (not expected on the default layout).
- **Stall breaking.** A carrier whose drop action is masked (belt slot full, shelf drop occupied) and an empty AMR whose only approach is masked would otherwise hold its cell forever; on every plant those cells sit on the single approach to a station. After three consecutive ticks without a move the AMR takes the first mask-true move in UP, DOWN, LEFT, RIGHT order and resumes its normal plan. Standing on a pickup cell waiting for stock is not a stall and never triggers a sidestep. `dispatch` uses its own three-tick counter with the same move order.
- **Supply lanes.** A supply lane is one infeed pickup cell plus the conveyor load cell it feeds (docs/04 section 2.1). A line has one load cell, so a plant never has more lanes than lines.
- **Posts and the roster.** A post is one pickup cell plus the drop cell it feeds: a supply post (lane `k`) or a takeaway post (one staging pickup cell to one offload pad). The posts of a floor are the supply posts in line order, then the takeaway posts in staging pickup order. The roster matches one robot to each post greedily: agents are taken in index order, and each takes the nearest free post's pickup cell by Manhattan distance, with the lower post slot on a tie. The roster is a pure function of the static map, so every robot computes the same one and no robot has to talk to another (invariant P1). A robot with no post is the spare crew: it holds its start bay and never enters a station cell. Every post cell is standable and reachable; a test checks both (T-CTL-8).

## 3. Controllers

### idle
Always NOOP. Used for tests and to watch disruptions without any control.

### random_valid
Chooses uniformly among the actions whose mask is true, using the keyed draw (stream `ctrl`, keys = (agent index, tick), master seed = the controller seed): the index is the draw modulo the number of valid actions, over the valid actions in ascending code order. Never uses global randomness.

### dispatch
Post roster planning for the multi-AMR plants, with turn taking and deadlock breaking.
- **Roster.** Each robot works its own post from the roster (section 2). The post's pickup cell is the platform it stands on and its drop cell is where its box goes; the drop goal follows the box, so a robot carrying a product always delivers it to a pad even if its post changed.
- **Turn taking on a shared queue.** All supply posts draw from the one infeed queue and all takeaway posts draw from the one staging queue, so the agent that resolves first would take every box and the others would never work. A supply post takes a box only on ticks where `tick % lanes` is its lane index; a takeaway post takes one only when the deliveries so far point at it (`delivered_count % takers`), or at once when staging holds two products, so the claw never waits. Measured: both takers work and both pads receive products on every two-pad plant (T-CTL-8).
- **Queues.** A robot one cell from a busy post waits there for up to six ticks, because a full belt slot is busy and not jammed. An empty robot waits one tick only: the carrier has the right of way.
- **Detours.** When the short route is blocked, an empty robot commits for 25 ticks to a longer route that keeps off other posts' platforms. Switching back every tick made a robot walk up and down one cell instead of around the robot in its way.
- **Deadlock breaking.** A robot blocked anywhere else steps aside after three ticks, starting from a direction rotated by its agent index, so two robots that block each other in a one-cell gap do not mirror the same sidestep forever.
- **Supplier travel window.** The pick cells of a plant share one narrow approach, so the suppliers leave their start bay in turn (40-tick window per lane). A robot already on its platform, or on its way, keeps working; only the departure from the bay waits.
- The claw behaves as in fixed_roles.

### fixed_roles
A scripted line with one robot per post; AMRs above the post count hold their start cell (section 2).
- **Post owner.** If not carrying: if the mask allows PICK, PICK; otherwise move toward the pickup cell of its post. If carrying: if the mask allows DROP, DROP; otherwise move toward the drop cell of its post, and a robot carrying a raw box with no supply post goes to the nearest belt load cell.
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

### pibt
Cooperative post work for floors with `amr_resolution: "simultaneous"` (docs/04 section 5), adapted from PIBT.
- **Roster.** Each robot works its post from the roster (section 2). The claw behaves as in fixed_roles.
- **Movement.** The robot asks for the first mask-true step that shortens its route to the post pickup, the post drop, or the nearest supply. On a simultaneous floor the mask ignores other AMRs, so the joint resolver settles contested cells: carriers win, then a rotation by tick. The controller needs no detours or sidesteps.
- **Avoidance.** When a requested move is refused (the robot did not move), or the mask blocks the shortest step on a sequential floor, the controller remembers the blocking cell for 60 ticks and routes around it with a temporary distance field. It returns to the short path when the memory expires.
- **Use.** `pibt` is tuned for simultaneous floors. On the default sequential floors use `dispatch`, which has turn taking and stall breaking.

### human
Returns the pending action supplied from outside (the viewer or an API call) for the agent, or NOOP if none (or, in the server's wait mode, the session pauses until one is supplied; docs/09 section 7). Never random, never reads the world.

## 4. Quality bar (tested in docs/12)

- Every controller returns only mask-true actions over full episodes on every preset.
- Controllers are deterministic: same inputs and seed give the same actions.
- On the `nominal` preset with seeds 0..9, `fixed_roles` and `greedy_nearest` each deliver at least 80% of arrived boxes on average; the 80% bar exposes bugs, it is not a performance target. `recovery_aware` must deliver at least as many boxes as `idle`, which delivers none.
- Liveness: on every built-in plant layout, `dispatch` delivers at least one box per ten ticks over 300 ticks and no AMR spends 120 consecutive ticks holding a box without acting. A plant that delivers nothing while every conservation check passes is a bug, not a hard scenario.
- Allocation: every post belongs to at most one robot, every post cell is reachable, a plant never runs a crew with more than two robots and no post, every post owner is busy for at least a tenth of a 300-tick shift, the crew works every post but one, and both pads of a two-pad plant are used (T-CTL-8).
- Ranking claims between controllers are not tested; the MVP only guarantees that they work.
