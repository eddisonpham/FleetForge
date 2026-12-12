# 05. Agents, actions, observations, rewards

The world rules are in docs/04. Disruption effects are in docs/06. Observation delay and dropout parameters are here.

## 1. Agents

| Agent id | Type | Actions | Observation length |
| --- | --- | --- | --- |
| amr_0 | AMR | 7 | 34 |
| amr_1 | AMR | 7 | 34 |
| claw_0 | Claw | 3 | 28 |

Order is always amr_0, amr_1, claw_0. Conveyors, the infeed, staging and the shelf are passive environment components. Every agent acts every tick. Every action carries a source tag (docs/07): human, scripted, heuristic, random, or learned (reserved).

## 2. Actions

### AMR (Discrete 7)
| Code | Name | Meaning |
| --- | --- | --- |
| 0 | NOOP | Do nothing |
| 1 | UP | Move to (x, y-1) |
| 2 | DOWN | Move to (x, y+1) |
| 3 | LEFT | Move to (x-1, y) |
| 4 | RIGHT | Move to (x+1, y) |
| 5 | PICK | Pick from the infeed or staging box at the AMR's cell, per docs/04 |
| 6 | DROP | Drop onto belt A or deliver to the shelf, per docs/04 |

### Claw (Discrete 3)
| Code | Name | Meaning |
| --- | --- | --- |
| 0 | NOOP | Do nothing |
| 1 | PICK | Start an acquire from belt B slot 4 |
| 2 | RELEASE | Start the transfer to staging |

## 3. Action masks

A mask is a list of booleans, one per action. NOOP is always true.

AMR masks (evaluated on the start-of-tick state):
- Move actions are true if the target cell is in the grid, standable, and not occupied by an AMR at the start of the tick.
- PICK is true if the AMR is not carrying, is on the infeed pick cell with a non-empty infeed, or on the staging pick cell with a non-empty staging.
- DROP is true if the AMR carries a box and is on the belt load cell with an unprocessed box and belt A slot 0 empty, or on the shelf drop cell with a processed box and shelf space.

Claw masks: PICK is true if the phase is IDLE and belt B slot 4 holds a box. RELEASE is true if the phase is HOLDING.

Masks reflect nominal rules only. They never encode disruptions (invariant P2). An unavailable AMR's mask is unchanged; its actions are silently forced to NOOP by the simulator.

## 4. Observation levels

| Level | Name | Content |
| --- | --- | --- |
| 0 | O0 oracle | O1 content plus the oracle block (active fault flags and severities) |
| 1 | O1 symptom-only | Local state and current remote status fields; no fault information |
| 2 | O2 delayed and lossy | O1 with every remote field delayed by 3 ticks and independently missing with probability 100 permille |

All observations are int32 vectors of fixed length (34 for AMRs, 28 for the claw) at every level. Oracle slots are zero at O1 and O2 (a test enforces this). The missing value is -1.

Field kinds: **local** (the agent's own state or static position flags; never delayed, never dropped), **remote** (status of other equipment; subject to delay, dropout, and missing values), **oracle** (privileged fault data, O0 only).

### 4.1 AMR layout (length 34)
| Index | Name | Kind | Value |
| --- | --- | --- | --- |
| 0 | tick_permille | local | tick * 1000 // horizon |
| 1 | own_x | local | 0..19 |
| 2 | own_y | local | 0..11 |
| 3 | own_carrying | local | 0 none, 1 carrying an unprocessed box, 2 carrying a processed box |
| 4 | own_unavailable | local | 1 while an AMR-unavailable event covers this AMR (a unit knows when it is offline; this is the only fault-derived field outside the oracle block) |
| 5 | at_infeed_pick | local | 1 if on the infeed pick cell |
| 6 | at_belt_load | local | 1 if on the belt load cell |
| 7 | at_staging_pick | local | 1 if on any staging pickup cell (docs/04 section 2.1) |
| 8 | at_shelf_drop | local | 1 if on the shelf drop cell |
| 9 | peer_x | remote | other AMR x |
| 10 | peer_y | remote | other AMR y |
| 11 | peer_carrying | remote | 0 none, 1 unprocessed, 2 processed |
| 12 | infeed_count | remote | 0..6 |
| 13 | belt_count | remote | 0..250 (boxes on every conveyor line) |
| 14 | belt_end_count | remote | 0..5 (boxes on the output line) |
| 15 | claw_phase | remote | 0..4 |
| 16 | staging_count | remote | 0..2 |
| 17 | belt_end_occupied | remote | 0 or 1 (the output line's last slot is full) |
| 18 | belt_entry_free | remote | 0 or 1 (slot 0 of the supply line empty) |
| 19 | delivered_count | remote | boxes delivered so far |
| 20..26 | fault_flag[0..6] | oracle | 0 or 1 per target (section 4.3) |
| 27..33 | fault_severity[0..6] | oracle | permille value, 0 if inactive |

### 4.2 Claw layout (length 28)
| Index | Name | Kind | Value |
| --- | --- | --- | --- |
| 0 | tick_permille | local | as above |
| 1 | claw_phase | local | 0..4 |
| 2 | claw_timer | local | ticks remaining in the current phase |
| 3 | holding | local | 1 in HOLDING, TRANSFERRING, RELEASING |
| 4 | belt_end_occupied | local | 0 or 1 (the claw's own pick slot) |
| 5 | belt_end_count | remote | 0..5 |
| 6 | belt_count | remote | 0..250 |
| 7 | staging_count | remote | 0..2 |
| 8 | staging_free | remote | 1 if staging has space |
| 9 | infeed_count | remote | 0..6 |
| 10 | amr0_x | remote | |
| 11 | amr0_y | remote | |
| 12 | amr1_x | remote | |
| 13 | amr1_y | remote | |
| 14..20 | fault_flag[0..6] | oracle | as in 4.3 |
| 21..27 | fault_severity[0..6] | oracle | as in 4.3 |

### 4.3 Oracle block targets
Indices 0..6 are the two-line, two-AMR target space: 0 belt_a (line 0), 1 belt_b (the last line), 2 claw, 3 amr_0, 4 amr_1, 5 demand, 6 sensor. The oracle block stays 7 wide on every layout; docs/06 section 1.1 gives the layout-dependent index space that the event table uses. The severity is the event's numeric severity (docs/06): speed permille for belts, failure probability for the claw, 1000 for AMR unavailability, the multiplier for demand, 1000 for sensor dropout.

### 4.4 Delay, dropout and missing values
- **Delay (O2):** a remote field reports the value from tick t-3, using the initial world for ticks before 3. The simulator keeps a history of the last 3 remote snapshots, and that history is part of the snapshot and restore contract (docs/07).
- **Missing at O2:** after delay, each remote field of each agent is independently replaced with -1 when a keyed draw (stream `sensor`, keys = agent index, field index, tick) modulo 1000 is below 100.
- **Sensor dropout events (O1 and O2):** while a sensor-dropout event covers an agent, all of that agent's remote fields are -1. Dropout does not apply at O0.
- Local fields are never affected by delay, dropout or missing values.

### 4.5 No leakage
Observations are computed only by `observation.builders` from the world state, the sensor mask, the history buffer, and keyed draws. A test perturbs every privileged world field that is not part of the listed layout (for example box arrival ticks, shelf contents, unrelated counters) and requires the O1 and O2 observations to be unchanged (T-OBS-3). At O1 and O2 the oracle block is all zero; `own_unavailable` is the one allowed exception (section 4.1).

## 5. Rewards

Rewards are integers in milli-reward units. The reward specification version is `r1`, recorded in every episode.

| Component | Scope | Value | When |
| --- | --- | --- | --- |
| delivered | team | +1000 per box | Each box delivered this tick |
| rejected | team | -500 per box | Each arrival rejected this tick |
| dropped | team | -1000 per box | Each box dropped this tick |
| queue | team | -2 per box | Boxes in the infeed, on belts, and in staging at the end of the tick |
| invalid_action | agent | -10 | The agent's action was invalid (before sanitizing) this tick |

Per-agent scalar reward = team components summed + that agent's own components. Both the per-agent scalar and every component (team parts once per tick; agent parts per agent) are recorded (docs/07). Reward components are never recomputed from the scalar; the scalar is always the sum of its components.

## 6. Privileged state channel

`privileged_state()` returns the ground-truth world vector defined in docs/09 section 3. It is available to environments and tools, never inside observations.

## 7. Formal framing (documentation only)

Each scenario is a cooperative partially observable stochastic game with a shared team reward plus small agent-specific terms. At O0 with a joint controller it reduces to a centralized decision problem. The MVP does not implement any solver; this framing is stated so that later releases match it.
