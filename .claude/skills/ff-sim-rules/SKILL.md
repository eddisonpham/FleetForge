---
name: ff-sim-rules
description: Use when implementing or changing FleetForge world rules (demand, belts, claw, AMRs, tick order, masks, rewards, overlays). Gives the method, the ordering pitfalls and the contract-test recipe.
---

# ff-sim-rules

The rules in docs/04 are exact. Your job is to transcribe them into small pure-integer functions and to prove each with a hand-built world.

## Method

1. Read the rule in docs/04 and the related mask in docs/05. Write the rule as a short numbered list in the brief, with the tick at which each effect lands.
2. Implement it as a function that mutates the world state it is given and returns nothing, or a small result object for counters and events. One rule per function; the tick function only calls them in order.
3. Use test helpers to construct the exact situation (for example "belt B slot 4 holds box 0, claw IDLE"), apply the rule for the number of ticks required, and assert the full resulting state, not only the field you care about.
4. Add the invariant checker call to every contract test that mutates the world.
5. Add a property test over random valid actions once more than one rule is wired together.

## Pitfalls that cost the most time

| Area | Pitfall |
| --- | --- |
| Tick order | The order is sanitize, demand, claw, AMRs, belts (B then A), rewards, advance, event refresh, history. Reordering silently changes behavior and golden traces |
| Masks | Evaluated from the start-of-tick state, before demand or any movement |
| Belts | Process slots front to back. Belt B before belt A. Progress accumulates and subtracts exactly 2000; do not clamp or reset it |
| Claw | One phase handled per tick, no chaining. PICK at t holds at t+2; RELEASE at t+3; staging append and IDLE at t+7. Failed grasps leave the box where it was. The two draws use keys (tick, 0) and (tick, 1) |
| Claw staging wait | RELEASING with a full staging consumes no draw and changes nothing |
| AMRs | Resolve in id order, each seeing earlier AMRs' effects. A cell vacated this tick may be entered. A blocked move counts `blocked_moves`, not `invalid_actions` |
| Counters | `exit_supply` on belt A entry, `exit_transport` on successful acquire, `exit_transfer` on staging append, `delivered` on shelf delivery |
| Invalid actions | Become NOOP before any rule runs; count once; the reward component applies for the agent that sent it |
| Unavailable AMR | Action forced to NOOP with no penalty; stays in its cell |
| Overlays | Read from overlays at the time of the rule; never recomputed inside a rule |

## Integer idioms

- Probabilities in permille: an event happens when `draw_mod(seed, stream, 1000, keys) < p`. Multiply before dividing: `arrival * multiplier // 1000`, then cap at 1000.
- Accumulators: add speed, subtract the period when reached; keep remainders exactly.
- Time-in-system and similar values are tick differences, never durations from a clock.

## Changing a rule later

Any change that alters dynamics bumps `simulator_version`, regenerates golden traces through the documented command, and needs a decision entry with the reason. Do this only if the spec itself is changed; otherwise the code is wrong, not the rule.
