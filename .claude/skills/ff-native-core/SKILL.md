---
name: ff-native-core
description: Use for steps 16 to 21 of the FleetForge build, whenever writing or changing C++ or C code under native/, the nanobind bindings, the CMake build, or backend selection. Gives the method for a bit-exact port of the Python reference core.
---

# ff-native-core

The native core is a second implementation of a simulator whose Python reference already exists and is validated. The job is a faithful port, not a redesign. Read docs/15 fully before starting.

## Method (per module)

1. **Read the reference.** Open the Python module and the spec section it implements. Port the behavior and the order of operations literally, including the places where a draw is or is not consumed.
2. **Test first, at the lowest level.** Write the C++ unit test (with `native/tests/check.hpp`) or the Python test through the binding that compares against the Python reference. Differential testing against the reference is the main tool: random inputs in, equal outputs required.
3. **Port.** Fixed-size arrays, fixed-width integers, no floats, no unordered containers, no hidden state (docs/15 section 7). One responsibility per file, under 500 lines.
4. **Compare.** Run the differential tests. On the first mismatch, stop and use skill `ff-debug`: find the first divergent tick, then the first divergent field in the canonical state. Fix the native code. Never touch the Python reference or a golden trace to make the port pass.
5. **Sanitize.** After each module, build with `FLEETFORGE_SANITIZE` and run the unit tests. Fix every report.

## Pitfalls specific to this port

- BLAKE2b must use the 8-byte digest parameter (a different algorithm run from a truncated 64-byte digest), not a truncation of the longer digest.
- Integer division and modulo: values are non-negative where draws are involved, but check every signed division against Python's floor semantics. Python `//` and `%` floor; C++ truncates toward zero. Reproduce the Python results explicitly wherever an operand can be negative.
- Canonical JSON: sorted keys by code point, no spaces, minus signs only, no leading zeros. Compare bytes, not parsed values.
- Order effects: AMRs in id order, belt B before belt A, masks from start-of-tick state, event refresh after the counter advances. Copy the order from docs/04 section 6.
- The observation history is part of the snapshot; delay and dropout draws are keyed by agent, field and tick, never consumed sequentially.
- Do not use `std::sort` with an unstable comparator on records with equal keys; the event ordering rule of docs/06 section 3 must be a total order.
- Padding: the privileged vector and observations use -1 padding exactly as specified; buffers have fixed lengths (34, 34, 28; 53).
- Output buffers are written entirely every step (no stale values from the previous tick).
- No exception crosses the C ABI; errors are status codes, translated to Python exceptions in the binding.

## Build and bridge checklist

- Verify the installed nanobind, scikit-build-core and CMake behave as the code assumes (CLAUDE.md T3); read their help or source rather than recalling.
- Keep the module name `fleetforge._native` and the version handshake exact.
- After each build, run the Python suite with `FLEETFORGE_BACKEND=py` to prove the reference path is untouched (invariant N4).
- Never enable `auto` to pick native until step 20's equivalence sweep passes.

## Performance work (step 21 only)

Profile first (perf, valgrind callgrind, or timing counters in a benchmark harness) and change one thing at a time. After every change re-run the equivalence sweep and the golden traces. Only optimizations on the allowed list in docs/15 section 7 are permitted. A faster build that is not bit-exact is a failed build.

## Output

Per module: what was ported, the differential test that proves it, and the result line from the run.
