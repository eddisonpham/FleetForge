---
name: ff-determinism-guard
description: Use after any change to FleetForge core packages (world, dynamics, disruptions, observation, sim, rng) or to the native core, and before closing steps 07 to 21. Audits for nondeterminism and for ground-truth leakage with greps and executable checks.
---

# ff-determinism-guard

Reproducibility is the product's main asset (invariants D1 to D3, P1, P2). Run this audit; do not rely on reading the code once.

## A. Static audit of the core

Search `src/fleetforge/{rng.py,world,dynamics,disruptions,observation,sim}` and report every hit with a verdict (fix or justified):

| Hazard | Search for |
| --- | --- |
| Floats | `float(`, a `/` used on state values (true division), `round(`, `math.`, decimal literals such as `0.` or `1e` |
| Randomness | `import random`, `random.`, `numpy.random`, `secrets`, `uuid`, `os.urandom` |
| Time | `time.`, `datetime`, `perf_counter` (allowed only outside the core, for bench and the recorder's `created_utc`) |
| Unordered iteration | `set(`, `{` set literals, `frozenset`, iterating a dict whose insertion order is not fixed by construction |
| Identity and hash | `hash(`, `id(` |
| Global state | module-level mutable variables, `global`, class-level mutable defaults |
| Environment | `os.environ`, `sys.argv`, file reads inside the core |

Controllers and the recorder have separate rules: controllers use only keyed draws for randomness; the recorder may read the clock only for `created_utc`.

## B. Executable checks

1. **Double run.** Run the same scenario, seeds, controller twice in one process; compare every state hash and the chain digest.
2. **Hash seed variation.** Run the double-run test under `PYTHONHASHSEED=1`, `2` and `random`; all chains must match.
3. **Snapshot midpoint.** At tick 300, snapshot, continue the original to the end, restore into a fresh simulator, continue it, compare series. Include level 2 so that history is covered.
4. **Replay.** Record an episode, replay exactly, compare hashes and observations.
5. **Schedule independence.** Generate the event schedule under two different controllers and compare the event tables.
6. **Draw independence.** Remove one event from the schedule and confirm that no other keyed draw changes (compare the state series before the first removed onset).

## C. Privilege audit

1. Grep imports in `controllers/` and any module that consumes observations: none may import `world` or `dynamics`. T-ARCH-1 must pass.
2. Run the perturbation test T-OBS-3: change every non-layout world field and confirm level 1 and 2 observations are identical.
3. Confirm masks use nominal rules only (T-MSK-3).
4. Check the viewer and server: ground-truth data may go to the viewer (privileged channel) but never into an observation vector.

## D. Native core audit (from step 16)

1. Run the static native audit (T-NAT-18) and review every hit in `native/src` and `native/include`: `float`, `double`, `rand`, `<random>`, `random_device`, `time(`, `<chrono>`, `unordered_`, `getenv`, `static` mutable variables, `-ffast-math`, `-march=native` in the CMake flags.
2. Check signed division and modulo against Python floor semantics wherever an operand can be negative.
3. Run the equivalence sweep (T-NAT-10) and confirm zero mismatches; run the golden traces on both backends.
4. Run the sanitizer build (`make native-sanitize`); any report is a failure.
5. Confirm the backend never appears in hashed state: record the same episode on both backends and compare chain digest and episode id.

## Output

A short table: hazard, hits, verdict. Any unresolved hit means VALIDATE cannot pass. Fixes for determinism bugs outrank all other work.
