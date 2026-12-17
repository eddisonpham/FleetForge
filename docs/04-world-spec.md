# 04. World specification

This file is the single source of truth for the world: geometry, constants, entity state, and the exact order of the tick update. Actions, masks, observations and rewards are in docs/05. Disruption effects are in docs/06.

Versions: catalogue 1.0.0, simulator 0.1.0 (the first release's `version.py` values).

## 1. Space and time

- Grid: width 20 (x = 0..19), height 12 (y = 0..11). Origin top-left, x to the right, y downward.
- Moves: UP is (0, -1), DOWN is (0, +1), LEFT is (-1, 0), RIGHT is (+1, 0).
- One tick is one simulated second and one decision step for every agent. The default horizon is 600 ticks; the episode is truncated when the tick counter reaches the horizon. `terminated` is always false in the MVP (reserved).
- All quantities are integers. Belt speeds and probabilities are in permille (parts per thousand).

## 2. Static layout (layout `default_workflow`)

| Element | Cells | Standable | Notes |
| --- | --- | --- | --- |
| Infeed buffer | (1,5) | no | FIFO of waiting boxes |
| Infeed pick cell | (2,5) | yes | An AMR picks from the infeed here |
| Belt load cell | (3,5) | yes | An AMR drops onto belt A slot 0 from here |
| Belt 0 (`belt_0`) | (4..8,5) | no | Slots 0..4 at x = 4..8 |
| Belt 1 (`belt_1`) | (9..13,5) | no | Slots 0..4 at x = 9..13; slot 4 is the claw pick slot |
| Claw base | (14,5) | no | Fixed |
| Staging | (15,5) | no | FIFO of processed boxes |
| Staging pick cell | (16,5) | yes | An AMR picks from staging here |
| Shelf drop cell | (17,5) | yes | An AMR delivers here |
| Shelf body | x = 18..19, y = 3..8 | no | Sink |
| Static obstacles | (7,8), (8,8), (11,2), (12,2) | no | Make navigation non-trivial |
| All other cells | | yes | Free floor |

Cells outside the grid are not standable. Walls and floor tiles are visual only.

### 2.1 Offload pads and staging pickup cells

A layout may declare more than one offload pad: the primary `shelf_drop` cell plus
`extra_shelf_drops`. A product dropped on any pad becomes DELIVERED in the same shelf, so the van
loads it and the counters are unchanged. Every pad is standable; the AMR mask offers DROP on each
of them (docs/05). Every shipped plant declares two pads (D-055).

A layout may also declare more than one staging pickup cell: the primary `staging_pick` plus
`staging_picks`. Every such cell must touch the staging cell, and PICK takes the front product
from the same staging FIFO on any of them, so two robots can take products at once. Every shipped
plant declares two (D-055).

A supply lane is one infeed pickup cell plus one belt load cell. A line has at most one load cell,
because the cell loads `slot 0` of that line, so a layout never has more lanes than lines. Every
shipped plant gives every line a load cell, so each line has its own supplier post (D-055).

A layout may declare up to three spawn points: the primary `infeed_buffer`/`infeed_pick` pair plus
`extra_infeeds` and `infeed_picks`. Each spawn point owns its own FIFO queue of six boxes and its
own pickup cell, and every pickup cell touches its buffer. Admission rotates over the spawn points
in arrival order, so a second point doubles the raw supply without deeper queues. AMRs pick from
the queue of the spawn point they stand on (section 10).

A layout may declare up to three claw stations (`ClawSpec`): the primary `claw_base` on
`claw_belt` plus `extra_claws`. Each station picks from the final slot of its own belt, and two
stations never share a line. Staging and the shelf stay shared, so any claw can feed any staging
pickup and any product can use any offload pad.

A refiner (`ProcessorSpec`) sits on one belt cell of one line. It takes the box on that cell, holds
it for `ticks`, and puts it back as a refined product (`processed` 1) when the cell is free.
Refined boxes skip the assembler and go straight to staging. A broken refiner takes and releases
nothing, so its lane backs up behind it (section 9.6.3).

Initial world: amr_0 at (2,7), amr_1 at (16,7), both empty. Belts, infeed, staging and shelf empty. Claw IDLE with timer 0 and no held box. All counters zero. Belt speeds 1000. All overlays neutral (docs/06).

## 3. Constants

| Name | Value | Unit |
| --- | --- | --- |
| horizon | 600 | ticks |
| belt_slots | 5 | per belt |
| belt_period_permille | 2000 | progress needed to advance one slot |
| belt_nominal_speed | 1000 | permille (one slot advance every 2 ticks) |
| infeed_capacity | 6 | boxes |
| staging_capacity | 2 | boxes |
| shelf_capacity | 200 | boxes |
| arrival_permille | 90 | probability per tick that a box arrives. The claw cycle is 8 ticks (125 boxes per 1000 ticks), so nominal load is about 72%. Step 10 may lower this to as little as 70, with a decision entry, if the nominal controllers cannot meet their gate |
| claw_acquire_ticks | 2 | ticks |
| claw_transfer_ticks | 3 | ticks |
| amr_count | 2 | fixed in the MVP |
| warmup_ticks | 30 | no generated event starts before this tick (scenario-overridable, docs/09 section 6) |

Scenario files may override only the fields listed as overridable in docs/09 section 6. Anything else is a validation error.

## 4. Entities and state

All state is integers. `-1` means none.

### Box
`id` (assigned in admission order from 0, shared by raw boxes and products), `status`, `material`, `processed` (0 or 1), `arrival_tick`, `delivered_tick` (-1 until delivered), `shipped_tick` (-1 until shipped).
Status values: INFEED 0, ON_BELT 1, HELD 2, STAGING 3, CARRIED 4, DELIVERED 5, DROPPED 6, ASSEMBLING 7, SHIPPED 8, CONSUMED 9.
Location is implied by the container that holds the id (infeed list, belt slot, claw, assembler list, staging list, an AMR). Containers and box status must agree at all times. All admitted boxes stay in a `boxes` list in state; rejected arrivals never get an id. The `admitted` counter counts raw arrivals, `combined` counts products, and `admitted + combined == len(boxes)` holds at every tick (D-044).

### Infeed
One FIFO list of box ids per spawn point, at most 6 each. `World.infeed_buffers` holds every queue;
`World.infeed` is the first queue, kept for single-spawn tests.

### Belts
One belt object per conveyor line, in layout order. A line has `slots` (one entry per path cell, each a box id or -1), `progress` (permille accumulator) and `speed_permille` (nominal 1000, set by overlays). A layout may declare any number of lines; each line has 1..5 cells, line `k` starts next to the end of line `k-1` and receives boxes from it, and the last line feeds the claw. A layout may give the first lines load cells (with one infeed pickup cell per load cell), so several AMRs can supply different lines at once; a line without a load cell only receives boxes by hand-off.

### Claw
One claw object per station, in layout order. Each has `phase` (IDLE 0, ACQUIRING 1, HOLDING 2,
TRANSFERRING 3, RELEASING 4), `timer` and `held_box`. Phase and `held_box` agree: HOLDING,
TRANSFERRING and RELEASING imply a held box; IDLE and ACQUIRING imply none (during ACQUIRING the
box stays on the belt until the acquire succeeds). `World.claw` is claw 0.

### Staging
One FIFO list of finished product ids shared by every claw, at most 2.

### Refiner
One object per refining machine, in layout order: `box` (-1 when idle), `timer` and a state code
(0 idle, 1 running, 2 done, 3 broken). Section 10.3 defines intake, release and shutdown.

### Assembler
FIFO list of raw box ids, at most 4 (D-044). The claw releases into it; the assembler combines two raw boxes into one product (section 9).

### Van
`phase` (AWAY 0, DOCKED 1), `timer` and `load`. The van visits the shelf on a fixed cycle and takes products out of the building (section 9.4).

### AMR (amr_0 and amr_1)
`x`, `y`, `carrying` (box id or -1). An AMR moves one cell per tick when a move is valid.

### Shelf
Delivered boxes are counted by the `delivered` counter; each delivered box keeps its record (with `delivered_tick`) in the `boxes` list.

### Counters
`arrivals` (arrival draws that succeeded), `admitted` (raw boxes admitted), `rejected` (arrived but the infeed was full), `delivered` (products dropped on the shelf), `shipped` (products taken by the van), `combined` (products made by the assembler), `dropped`, `grasp_failures`, `blocked_moves`, `invalid_actions`, plus three stage-exit counters used for labels and metrics: `exit_supply` (boxes placed onto a conveyor), `exit_transport` (boxes taken off the last line by a successful acquire), `exit_transfer` (boxes released into the assembler). The takeaway stage exit is `delivered`; the sale exit is `shipped`.
Conservation: arrivals = admitted + rejected. admitted = shipped + dropped + combined + boxes currently in the system. delivered = shipped + shelf stock.

### Event runtime
Active event ids and the overlays derived from them (belt speeds, claw failure and drop probabilities, AMR unavailability mask, demand multiplier, sensor mask), recomputed by the event refresh (section 6) from the event schedule (docs/06).

## 5. Rules

### Demand
At each tick a keyed draw (stream `demand`, keys = (tick,)) decides arrival: the draw modulo 1000 is below the current arrival probability. That probability is `arrival_permille` times the demand multiplier (permille, 1000 when no surge) divided by 1000, capped at 1000. On arrival: arrivals increments. The target spawn point is `counters.arrivals % spawn_count`, so successive arrivals rotate. If that queue has space, admit a box there (status INFEED, `processed` = 0, `arrival_tick` = tick), otherwise `rejected` increments.

### Belts
Each tick, a belt adds its `speed_permille` to `progress`. While `progress` is at least `belt_period_permille`, subtract that amount and perform one advance (with speeds at most 1000 this happens at most once per tick).
An advance processes slots from the front (the last slot) toward slot 0. A box in slot i moves to slot i+1 if that slot is empty at that moment. A box in the last slot of a line moves to slot 0 of the next line if that slot is empty; a box in the last slot of the final line stays (it waits for the claw). A merge works the same way: line `k` may declare several sources, they are offered in line order, and the entry slot of the receiving line accepts one box per tick. That entry slot is the collision point. Because slots are processed front to back, a contiguous train moves together. Speed 0 never advances (a jam). Lines are updated last to first in each tick, so a hand-off can use a slot just freed. A box moving between lines changes no status (both are ON_BELT). Loading a line writes slot 0 of that line from its load cell.

### Claw
Every claw is evaluated once per tick, handling only its current phase (no chaining within a tick).
The rules below use claw `k`, its line and that line's final slot:
- IDLE: on action PICK (valid if the line's final slot holds a box), go to ACQUIRING with `timer` = 2.
- ACQUIRING: decrement `timer`. At zero, resolve the grasp with one keyed draw (stream `grasp`, keys = (tick, 0)): the grasp fails if the claw grasp-failure overlay is above zero and the draw modulo 1000 is below that probability. On failure, `grasp_failures` increments and the claw returns to IDLE (the box stays on the belt). Otherwise remove the box from belt B slot 4, set its status HELD, set `held_box`, increment `exit_transport`, and go to HOLDING.
- HOLDING: on action RELEASE, go to TRANSFERRING with `timer` = 3.
- TRANSFERRING: decrement `timer`. At zero, go to RELEASING.
- RELEASING: if the payload-drop overlay is above zero and a keyed draw (stream `grasp`, keys = (tick, 1)) modulo 1000 is below that probability, the box becomes DROPPED (`dropped` increments) and the claw goes IDLE. A refined box (`processed` 1) goes to staging when staging has space, with status STAGING and `exit_transfer` incremented; it never enters the assembler. A raw box goes to the assembler when that buffer has space, with status ASSEMBLING and `exit_transfer` incremented. If the target buffer is full, wait (stay in RELEASING, no draw consumed).
Timeline: PICK at tick t resolves at tick t+2; RELEASE at tick t+3 reaches RELEASING at tick t+6; assembler append and IDLE at tick t+7; the next PICK can start at tick t+8. The cycle is 8 ticks.

### AMRs
AMRs are resolved sequentially in id order, each seeing the world as already updated by earlier AMRs this tick.
- Move actions: if the target cell is in the grid, standable, and not occupied by an AMR at that moment, the AMR moves. Otherwise it stays and `blocked_moves` increments.
- PICK: the AMR takes the front box of the spawn queue whose pickup cell it stands on (when that queue is non-empty), or the front box of staging if it stands on any staging pick cell and staging is non-empty. It must not already carry a box. The box becomes CARRIED.
- DROP: valid if the AMR carries a box and either (a) it is on the belt load cell, the box is unprocessed, and the load line's slot 0 is empty: the box goes to slot 0, status ON_BELT, `exit_supply` increments; or (b) it is on the shelf drop cell, the box is a product (`processed` = 1), and the shelf has space: the box is DELIVERED, `delivered_tick` is set, `delivered` increments.
- An unavailable AMR (overlay) does nothing and stays in place, occupying its cell.

A layout may set `amr_resolution: "simultaneous"` (default `"sequential"`). In that mode the
move masks ignore other AMRs, and all moves resolve as one joint step after picks and drops: a
robot may enter a cell another robot leaves this tick, so swaps, following and rotations are
legal. A contested cell goes to a carrier first, then to the robot whose turn it is (a rotation
by tick, so no index always wins). A move whose target is held by a robot that stays is refused.
Each refused move increments `blocked_moves`. The default mode keeps every golden trace exact.
- NOOP does nothing.
Because masks are evaluated at the start of the tick, a PICK or DROP that passed sanitizing is always still valid at execution. If an implementation ever finds it invalid, that is a bug: raise an internal error, never silently skip.

### Box lifecycle
A raw box goes INFEED, CARRIED (by an AMR), ON_BELT (every line in turn), HELD (claw) and then ASSEMBLING. Two raw boxes with status ASSEMBLING become CONSUMED and one product appears in STAGING. The product is then CARRIED (second AMR trip) and DELIVERED on the shelf, and finally SHIPPED by the van. A box becomes DROPPED only through the claw's payload-drop effect. A consumed, delivered, dropped or shipped box never changes again.

## 6. Tick update order (the exact contract)

Precondition: the state at tick t already includes the overlays for tick t. The event refresh (step 8) runs at reset (for tick 0) and at the end of every step (for the next tick), so state, masks and observations at tick t always reflect the events active on tick t.

For tick t, given the joint action vector:

1. **Sanitize.** Compute action masks from the state at the start of the tick (before any change this tick). For each agent in order (amr_0..amr_{m-1}, then claw_0..claw_{c-1}): if the agent is unavailable (AMR overlay), its action becomes NOOP with no penalty. If the action is invalid under its mask, it becomes NOOP and `invalid_actions` increments (and the agent's invalid_action reward component applies, docs/05).
2. **Demand.**
3. **Claws**, in station order.
4. **Assembler** (section 9.2): combine at most one pair.
5. **AMRs**, in id order.
6. **Van** (section 9.4): dock, load or leave.
7. **Belts**: from the last line to the first line, honouring merges.
7a. **Refiners**: every machine finishes its cycle, puts the product back or takes the next box
    (section 9.6.3).
8. **Rewards and counters** (docs/05).
9. **Advance.** The tick counter becomes t + 1. If it equals the horizon, the episode is truncated.
10. **Event refresh** for the new tick: deactivate events whose end tick equals the new tick; activate events whose onset equals the new tick; recompute overlays. An event is active on ticks onset..end-1.
11. **History.** Store the raw remote-field snapshot for the new tick (docs/05 section 4.4).

A human-injected event (docs/06) is added between steps and triggers an immediate event refresh for the current tick.

## 7. World invariants (checked in tests and validators)

- Every live box id appears in exactly one container, consistent with its status; consumed, dropped and shipped boxes are in none.
- `admitted + combined == len(boxes)`; exactly `2 * combined` boxes are CONSUMED.
- No two AMRs share a cell; no AMR stands on a non-standable cell.
- Claw `phase`, `timer` and `held_box` are consistent (section 4).
- Conservation holds (section 4, counters).
- Belt slot contents are box ids or -1; no id appears twice.
- All counters are non-negative integers; belt speeds are within 0..1000.

## 8. Visual-only entities

Floor tiles, border walls, lights, decorative props and shadows have no state and no semantics. They never influence dynamics, navigation or observations. The scenario schema has no field that can give them semantics.

## 9. Materials, assembly, delivery and economics (D-044, D-045)

### 9.1 Materials and recipes
Nine materials: raw `wood` 0, `metal` 1, `plastic` 2; products `crate` 3, `panel` 4, `bin` 5, `plank` 6, `ingot` 7, `shell` 8.
An arriving raw box gets material `admitted_ordinal % 3`, so consecutive admissions differ and every pair of raw materials has a recipe. Recipes: wood+metal = crate, metal+plastic = panel, wood+plastic = bin, wood+wood = plank, metal+metal = ingot, plastic+plastic = shell. Mixed pairs pay more than two of a kind (section 9.5).

### 9.2 Assembly
The assembler holds at most 4 raw boxes. Once per tick, if it holds at least two boxes and staging has space, it takes the pair that sells for most: it scans every pair in the buffer, picks the product with the highest price, and breaks a tie with the earliest pair (D-047). It sets the two boxes to CONSUMED, appends one product box (status STAGING, `processed` 1, `material` = the recipe product) and increments `combined`. It handles at most one pair per tick and keeps the arrival order of the boxes it leaves in the buffer. Every product is counted per recipe (`World.product_counts()`), so a live frame and `summary.json` both report the product mix.

### 9.4 Delivery van
Constants: cycle 60 ticks, load window 8 ticks, capacity 6 products, first visit at tick 50 (D-048).
AWAY: `timer` decreases; at zero the van docks (`phase` DOCKED, `timer` = 8, `load` = 0).
DOCKED: while `load` is below capacity and the shelf holds products, take the oldest product (lowest id): status SHIPPED, `shipped_tick` = tick, `load` + 1, `shipped` + 1. Then `timer` decreases; at zero the van leaves (`phase` AWAY, `timer` = 60). A shipped box never changes again, so the shelf is a real buffer. A shorter cycle keeps the last products of a shift from waiting a whole cycle: every example plant now empties its shelf before the horizon.

### 9.6 Factory extension (v2)

The original MVP was one spawn, two lines, one claw. The current world keeps every MVP rule and
adds three independent extensions. Each one is off in the default layout, so old tests and golden
traces describe the same floor.

#### 9.6.1 Several spawn points
A spawn point is a buffer cell plus an adjacent pickup cell. `LayoutSpec.extra_infeeds` and
`infeed_picks` hold the second and third point. Demand rotates over them with
`counters.arrivals % spawn_count`, and an AMR picks only from the queue of the point it stands on.
Each queue holds `SPAWN_CAPACITY` (6) boxes and rejects independently. This is why two suppliers
can feed one merge without sharing a queue.

#### 9.6.2 Merging conveyors
A line declares `receives_from` (one upstream line) and `merge_from` (any more). All its sources are
collision candidates for its entry slot, offered in line order: the first source with a box in its
final slot hands it over when the entry slot is free, and the others wait with their boxes at the
end. One box enters per tick, so two lines never overlap. Lines are advanced last to first, so a
freed slot can be reused in the same tick.

#### 9.6.3 Refiners and machine shutdown
A refiner owns one cell of one line. Per tick: a finished cycle puts the box back into its cell if
that cell is free; otherwise a box on the cell is taken into the machine and its timer starts. On
release the box becomes a refined product (`processed` 1) and the material changes to the refined
product. A refined box that reaches a claw goes straight to staging, so refining is a second route
to the shelf that skips the assembler.
The `machine_breakdown` disruption (type index 7) targets a conveyor line and sets one bit per
refiner on that line in `Overlays.machine_mask`. A broken refiner neither takes nor releases, so the
lane backs up behind it until the event ends. This is the machine shutdown the examples simulate.

#### 9.6.4 Several claw stations
A claw owns one line. `ClawSpec` stores its id, base and line index; agents are `claw_0` (primary)
then `claw_1`, `claw_2`. Each has its own phase machine, mask and reward. Staging and the shelf stay
shared: any claw can fill staging and any product can land on any pad, so the two claws cooperate
through the same takers.

#### 9.6.5 Masks and observation
Masks are per station: `claw_mask(world, index)` reads that claw's phase and line. AMR PICK checks
the spawn point under the robot (or any staging pickup). The observation layout is unchanged; the
privileged vector gained explicit counts (docs/09 section 3). The viewer decodes those counts, so it
draws any floor without a fixed state length.

### 9.5 Economics
All integers, in `catalogue/materials.py`. Revenue is the price of every shipped product: crate 900, panel 1000, bin 1100, plank 400, ingot 450, shell 500. Costs: feedstock 60 per admitted raw box, operating 1 per tick, holding 2 per shelf product per tick, payload drop 250, rejection 40, blocked move 1, invalid action 5. `catalogue/economics.py` returns revenue, every cost line, the total cost, the net profit and profit per 1000 ticks; `summary.json` and every live frame carry that block, so the viewer and the recording always agree.
