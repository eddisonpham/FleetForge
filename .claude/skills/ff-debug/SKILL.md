---
name: ff-debug
description: Use when a FleetForge test fails, a replay or golden trace mismatches, a controller underperforms, or the viewer misbehaves. A structured procedure that finds the first divergence and the cause before changing code.
---

# ff-debug

State the cause in one sentence before you change anything (CLAUDE.md section 4). Guessing and patching is how regressions are born.

## 1. Classify the failure

| Symptom | Go to |
| --- | --- |
| A unit or contract test fails | 2 |
| Hash mismatch between two runs, a replay, or a golden trace | 3 |
| Observations or masks differ from expectations | 4 |
| A controller delivers too little or deadlocks | 5 |
| Server or viewer problems | 6 |
| Test passes alone but fails in the suite, or fails sometimes | 7 |

## 2. Test failures

1. Read the whole assertion message and the diff of expected and actual state.
2. Reproduce with the smallest case (one test, the shortest tick count).
3. Decide whether the code or the test is wrong by reading the spec line the test cites. If the test is wrong, fix it and log why (invariant E2).
4. Change one thing; re-run the single test; then the suite.

## 3. Hash or replay mismatches

1. Find the **first diverging tick**: compare the two state-hash series and stop at the first difference. The cause lies in the step before that tick.
2. Compare the privileged vectors at that tick and the tick before; list the differing indices. The differing field names the rule.
3. Restore a snapshot from the last matching tick, step once with logging on the suspected rule, and compare.
4. Check, in order: tick-order change, event refresh timing (events are refreshed at the end of the previous step), a draw with different keys, an action sanitized differently, a missing history push, iteration order.
5. For golden mismatches caused by an intended change: do not edit the golden. Follow docs/07 section 9 (decision entry, version bump, regeneration command).

## 4. Observation and mask differences

1. Print the layout table index and the expected source field for the differing slot.
2. Check the level (oracle slots zero at 1 and 2), the delay (level 2 uses tick t-3), and sensor masks (remote fields only).
3. Check for stale history after restore.

## 5. Controller problems

1. Record an episode and watch it in the viewer or print the first 60 ticks of positions, actions and masks.
2. Typical causes: a mask check missing, the distance field built with the wrong goal, AMRs oscillating because of the fixed neighbor order, memory of remote fields not updated when the value is -1, claw waiting because belt B slot 4 never fills (an upstream rule bug).
3. Rule bugs show up as every controller underperforming; controller bugs as one.

## 6. Server and viewer

1. Reproduce with the integration test client first; only then in a browser.
2. Browser: collect console errors and a screenshot through the e2e harness if available; verify the WebSocket messages against docs/09 section 7.2.
3. Never fix a viewer discrepancy by changing the server's state; the state is the truth.

## 7. Flaky or order-dependent tests

A flaky test is a bug (invariant E5). Look for shared mutable module state, unpinned hypothesis seeds, dict or set ordering, timing in the server tests (use awaitable conditions with bounded waits, not sleeps), and tests that mutate shared fixtures.

## Stop rule

Three distinct failed fixes for the same failure: stop, write the situation in `work/DECISIONS.md`, and apply the step's fallback from docs/11 or the simplest spec-compliant alternative.
