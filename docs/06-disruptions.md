# 06. Disruptions

Disruptions are seeded, typed, labeled events injected into the world. They are a core feature. All rates, severities and durations here are **synthetic design assumptions**, not empirical failure statistics; every output that reports them must say so (a note in `manifest.json`, the summary and the viewer).

World effects below are applied through overlays recomputed by the event refresh (docs/04 section 6). Observation effects are in docs/05.

## 1. Event types and families

| Index | Type | Family | Eligible targets (index) | Severity meaning | Duration ticks (default band) | Severity (default band) |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | belt_slowdown | conveyor | any conveyor line (section 1.1) | belt speed in permille | 20..60 | 300..700 |
| 1 | belt_jam | conveyor | any conveyor line (section 1.1) | fixed 0 (speed zero) | 10..30 | 0 |
| 2 | claw_grasp_failure | claw | claw | failure probability in permille | 30..80 | 300..700 |
| 3 | claw_payload_drop | claw | claw | drop probability in permille at release | 20..60 | 200..500 |
| 4 | amr_unavailable | amr | amr_0, amr_1, ... | fixed 1000 | 20..60 | 1000 |
| 5 | demand_surge | demand | demand | arrival multiplier in permille | 30..80 | 2000..3000 |
| 6 | sensor_dropout | sensor | sensor | fixed 1000 | 15..40 | 1000 |
| 7 | machine_breakdown | conveyor | any conveyor line (section 1.1) | fixed 1000 (the refiner stops) | 20..60 | 1000 |

Sensor dropout also carries `agents`: a bitmask over the agents (amr_0 = 1, amr_1 = 2, claw_0 = 4), value 1..7.

`machine_breakdown` targets a line, not a refiner: it stops every refiner that sits on that line
for the duration. A line with no refiner accepts the event but nothing changes, which keeps
scripted presets valid on the two-line default floor.

### 1.1 Target index space

The target index space follows the layout: `n` conveyor lines and `m` AMRs produce

| Target | Index | Name |
| --- | --- | --- |
| conveyor line `i` | `i` | `belt_a`/`belt_b` when `n = 2`, else `belt_i` |
| claw | `n` | `claw` |
| AMR `j` | `n + 1 + j` | `amr_j` |
| demand | `n + 1 + m` | `demand` |
| sensor | `n + 2 + m` | `sensor` |

With two lines and two AMRs (`default_workflow`) this is exactly 0 `belt_a`, 1 `belt_b`, 2 `claw`, 3 `amr_0`, 4 `amr_1`, 5 `demand`, 6 `sensor`, so a recorded two-line episode keeps its indices. A three-line, five-AMR plant spans 0..10 and any line may be faulted. Names are positional: `belt_a` always means line 0 and `belt_b` always the last line, so a scenario written for a two-line floor still loads on a longer chain, and `belt_i` addresses line `i` directly. A name or line index that the layout does not have is an invalid target.

A scenario may replace the severity or duration band of any type (docs/09 section 6). The `shifted_severe` preset uses the shifted bands in section 6.

## 2. World effects (overlays)

| Type | Overlay while active | Effect |
| --- | --- | --- |
| belt_slowdown, belt_jam | that belt's `speed_permille` = severity | Slower or stopped advance (docs/04 Belts) |
| claw_grasp_failure | claw grasp-failure probability = severity | Acquire may fail (docs/04 Claw) |
| claw_payload_drop | claw drop probability = severity | Release may drop the box (docs/04 Claw) |
| amr_unavailable | that AMR's bit set in the unavailability mask | The AMR does nothing and stays put |
| demand_surge | demand multiplier = severity | Arrival probability multiplied (docs/04 Demand) |
| sensor_dropout | sensor mask = the event's agent bitmask | That agent's remote observation fields become -1 at O1 and O2 (docs/05 section 4.4) |
| machine_breakdown | `machine_mask` has one bit per refiner on the target line | Those refiners take and release nothing; their lanes back up (docs/04 section 10.3) |

Neutral overlays: belt speeds 1000, probabilities 0, masks 0, demand multiplier 1000. With at most one active event per target (section 4), overlays never conflict.

Only root events are injected. Downstream effects (a jam backing up belt A, starvation of the claw, a growing infeed queue) come from the dynamics and are never recorded as separate events.

## 3. Event record

| Field | Meaning |
| --- | --- |
| event_id | Integer. Scheduled events get 0, 1, 2, ... after sorting all scheduled events by (onset, type index, target index). Human events get 10000, 10001, ... in injection order |
| type, family | From section 1 |
| target, target_index | Name and index of the affected entity |
| onset | First tick on which the event is active |
| end | First tick on which it is no longer active. `end` = min(onset + duration, horizon) |
| duration | End minus onset |
| severity | Per section 1 |
| params | Compact JSON text. For sensor_dropout: `{"agents": N}`. Otherwise `{}` |
| source | `generator`, `scripted` or `human` |
| recovery | `auto` for every event in the MVP |

## 4. Schedule generation (generator events)

The schedule is generated once at reset, from the event seed and the scenario, **independent of world state and controllers**. Therefore all controllers face identical disruptions under the same seeds. The recorded event table, not the generator, drives replay (docs/07).

Per-type rates are integers in parts per million per tick (`rates_ppm`). They are the discrete form of a constant event hazard: the probability of at least one event of a type in a tick is approximately the rate.

Algorithm. Start with the scenario's scripted events (section 5), validated by the eligibility, one-per-target and AMR rules below. Then for each tick `t` from `warmup` to `horizon - 1`, and for each type index in ascending order:

1. If the type's rate is zero, skip.
2. Onset draw: stream `onset`, keys (type index, t), modulo 1,000,000. If it is not below the rate, skip.
3. Sample marks with keyed draws, stream `mark`, keys (type index, t, field):
   - field 0: target = eligible_targets[draw modulo count].
   - field 1: severity = low + draw modulo (high - low + 1) (fixed-severity types skip this).
   - field 2: duration = low + draw modulo (high - low + 1).
   - field 3 (sensor_dropout only): agents = 1 + draw modulo 7.
4. Compute onset = t and end = min(t + duration, horizon).
5. Reject the candidate (do not redraw) if any rule fails:
   - **Same-target rule:** for every existing event e on the same target, either t >= e.end + cooldown, or end + cooldown <= e.onset. This also forbids overlap on one target.
   - **Concurrency rule:** for every tick in [onset, end), the number of existing events active on that tick must be below `max_concurrent`.
   - **AMR rule (amr_unavailable only):** the other AMR has no existing event overlapping [onset, end). Both AMRs are never down together.
6. Otherwise accept it with source `generator`.

After generation, sort all events (scripted and generated) by (onset, type index, target index) and assign event ids.

Defaults: `warmup` 30, `cooldown` 15 ticks, `max_concurrent` 2. Rates default to zero for every type.

## 5. Scripted and human events

**Scripted events** are listed in the scenario (`disruptions.scripted`) with explicit type, target, onset, duration, and optional severity and agents. They get source `scripted`. They must satisfy eligibility and the same-target rule against each other; they do not count against `max_concurrent`.

**Human injection** is an operation on a running simulator between steps (docs/09). It takes a type, a target, a duration and an optional severity (default: the midpoint of the type's default band, using integer division). The event starts at the current tick, so it takes effect immediately and is visible in the current observation. It is validated for eligibility, the same-target overlap rule (no overlap, cooldown not applied), and the AMR rule; `max_concurrent` is not applied. A rejected injection returns a reason and changes nothing. An accepted one is added with source `human`, id 10000 upward, and triggers an immediate event refresh for the current tick. The recorder stores it in the event table like any other event.

## 6. Scenario presets and tiers

| Preset | Tier | Enabled rates (ppm) | max_concurrent | Observation level | Notes |
| --- | --- | --- | --- | --- | --- |
| nominal | nominal | none | 2 | 1 | The default scenario |
| single_conveyor | single | belt_slowdown 3000, belt_jam 3000 | 1 | 1 | |
| single_claw | single | claw_grasp_failure 3000, claw_payload_drop 3000 | 1 | 1 | |
| single_amr | single | amr_unavailable 5000 | 1 | 1 | |
| single_demand | single | demand_surge 5000 | 1 | 1 | |
| single_sensor | single | sensor_dropout 5000 | 1 | 1 | |
| compound_conveyor_claw | compound | belt_slowdown 3000, belt_jam 2000, claw_grasp_failure 3000, claw_payload_drop 2000 | 2 | 1 | |
| compound_amr_demand | compound | amr_unavailable 4000, demand_surge 4000 | 2 | 1 | |
| shifted_severe | shifted | all seven types at 3000 | 3 | 1 | Shifted bands: belt_slowdown severity 100..400, duration 40..100; belt_jam duration 20..60; claw_grasp_failure severity 600..900, duration 50..120; claw_payload_drop severity 400..800, duration 40..100; amr_unavailable duration 40..100; demand_surge severity 3000..4000, duration 50..120; sensor_dropout duration 30..80 |
| recovery_scripted | recovery | none (scripted only) | 2 | 1 | Scripted: belt_jam on belt_b at tick 150 for 25; claw_grasp_failure severity 800 at tick 300 for 60; amr_unavailable on amr_1 at tick 400 for 40; sensor_dropout agents 7 at tick 450 for 20 |
| machine_faults | compound | machine_breakdown 2500 | 2 | 1 | Scripted: machine_breakdown on belt_a at 80 for 45; machine_breakdown on belt_b at 220 for 35; belt_jam on belt_b at 330 for 25. Generated machine faults hit every line |

Eleven presets ship in `scenarios/`. The default floor is `default_workflow`; an example run may retarget a preset at a plant layout, and the machine faults then hit that plant's refiners. All presets use horizon 600, arrival_permille 90, and seeds world 0, events 1, sensor 2, controller 3 unless overridden.

Expected sanity (tested): over seeds 0..9, each non-nominal generated preset yields at least one event in at least 8 of 10 seeds.

## 7. Ground-truth labels and derived cascade labels

Every event record is itself a ground-truth label. Derived consequence labels are computed by counterfactual replay (docs/07 section 8), never by the generator.

Stages: supply 0, transport 1, transfer 2, takeaway 3. The cumulative stage exit counts are `exit_supply`, `exit_transport`, `exit_transfer`, `delivered` (docs/04 counters). Root stages by target: any conveyor line (section 1.1) → {1}; claw → {2}; every amr_j → {0, 3}; demand → {0}; sensor → {} (no physical stage).

For an event k, let F be the run with it and C the run with it removed (same seeds, same controllers or recorded actions). Let the window be [onset, min(end + 30, horizon)]. For each stage s, the deficit at tick t is exit_s(C, t) - exit_s(F, t).

| Label | Definition |
| --- | --- |
| stage_deficit | Maximum deficit over the window, per stage (4 integers; negative values kept) |
| stage_latency | Per stage, the first tick in the window where the deficit is at least 1, minus the onset; -1 if never |
| affected_stages | Stages whose maximum deficit is at least 1 |
| cascade_depth | The largest distance from an affected stage to the nearest root stage of the event; 0 if only root stages are affected; -1 if there are no root stages or nothing is affected |
| time_to_first_symptom | The minimum non-negative stage_latency; -1 if none |
| delta_delivered, delta_rejected, delta_dropped | Final C counters minus F counters |

Labels are stored with the counterfactual mode and the reference controller that produced them. They describe the scenario and the controller together; do not present them as properties of the disruption alone.
