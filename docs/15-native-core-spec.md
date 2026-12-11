# 15. Native core (C++20) and C ABI

This file owns everything about the compiled part of FleetForge: which languages do what, what the native engine contains, how it is built, how it connects to Python, and the contract that makes it interchangeable with the Python reference core. The rules of the world are not repeated here; they live in docs/04 to 07.

## 1. Purpose and precedence

The Python core (docs/03 layers 4 to 7) is the **reference implementation**: readable, specified, and the oracle for all tests. The native core is a second implementation of the same simulator, written for speed. It is built after the Python path is complete and validated (docs/11 steps 16 to 21), and it never replaces the Python path.

Precedence rule: if the two disagree, the Python reference is right and the native core has a bug, unless a spec change is made on purpose, in which case both change together and golden traces are regenerated with a decision entry (invariant N1).

## 2. Languages and their roles

| Language | Role | Where |
| --- | --- | --- |
| Python 3.12 | Orchestration: scenario handling, controllers, recording, replay, labels, PettingZoo wrapper, server, CLI; and the reference simulation core | `src/fleetforge/` |
| C++20 | The native simulation engine: keyed RNG, hashing, world, dynamics, disruptions, observations, canonical serialization, snapshot | `native/src/`, `native/include/` |
| C11 | A stable C ABI header over the engine and a pure-C smoke test proving the ABI is usable without C++ | `native/include/fleetforge_c.h`, `native/tests/c_smoke.c` |
| TypeScript | The browser viewer | `frontend/` |
| CMake and Make | Build orchestration | `native/CMakeLists.txt`, `Makefile` |

Considered and not chosen for Release 0.1 (all remain possible later through the C ABI): Rust (a second compiled toolchain with no benefit over C++ here), WebAssembly (the viewer is server-driven by design, docs/10), Cython or Numba (weaker control over determinism and a poorer fit for the bit-exact contract), GPU kernels (the world is tiny and branchy).

## 3. What is native and what is not

| Native (C++) | Stays Python |
| --- | --- |
| `draw` and the four seeds; BLAKE2b with an 8-byte digest; SHA-256 | Scenario files, validation, scenario hash, presets, overrides |
| World state, box records, invariants | Controllers and pathfinding |
| Demand, belts, claw, AMRs, tick, masks, rewards | Recording, validators, summaries, episode folders |
| Event schedule generation, overlays, human injection | Replay and counterfactual orchestration, labels |
| Observation building, history, delay, dropout, levels | PettingZoo wrapper, server, CLI, viewer |
| Privileged state vector, canonical JSON, state hash, snapshot and restore | |

The native engine does no file or YAML parsing and does not know scenarios as files. Python converts the resolved scenario into a flat array of 64-bit integers (section 6) and hands that over.

## 4. Equivalence contract (normative)

For the same resolved scenario, seeds and action sequence, both engines must produce **identical** values for every one of:

1. the state hash at every tick, and the canonical state bytes (docs/07 section 3);
2. the privileged vector (docs/09 section 3);
3. observation vectors, masks, rewards, reward components, executed actions and validity flags for all agents, at all three observation levels;
4. the event table (generated, scripted and human events, with their ids), the started and ended event ids per tick, and injection results including the rejection reason codes;
5. snapshot and restore behavior (a restored engine continues identically).

The backend never appears inside hashed state. Two episodes recorded with different backends from the same inputs have the same chain digest and therefore the same episode id and the same table contents; only `manifest.backend` and `created_utc` differ.

Mismatch procedure: skill `ff-debug` (find the first divergent tick and field using state hashes, then the canonical state). Never edit a golden trace to make the native core pass.

## 5. Engine contract

Both engines (Python and native) are used through the same internal interface by the `Simulator` facade (docs/03, docs/09). Operations:

| Operation | Behavior |
| --- | --- |
| create(config) | Build an engine from the flat config (section 6). Rejects malformed config |
| reset() | Return to tick 0 with the scenario seeds; regenerate the schedule; return observations and masks |
| step(actions) | Three action codes in agent order. Returns observations, masks, rewards, components, executed actions, validity flags, truncated, started and ended event ids |
| observe(agent), masks() | Current tick, no stepping |
| privileged_state() | The integer vector of docs/09 section 3, length 54 + 7 per belt beyond two + 4 per AMR beyond two |
| state_hash(), canonical_state_json() | Hex digest and exact canonical bytes. The hash is computed on request, not on every tick |
| events() | The full event table as integer and string tuples in the order of docs/07 section 5.4 |
| inject_event(type, target, duration, severity, agents) | Returns the event id or a rejection reason code (docs/06 section 5) |
| snapshot() and restore(snapshot) | Opaque self-contained blob. Restoring into an engine created from the same config |
| load_canonical_state(dict) | Replace the world with one described by a canonical state dictionary (docs/07 section 3). For tests and cross-checking only: it is exposed by the Python binding, not by the C ABI, and it converts a dictionary into the native structs without parsing JSON |
| tick | Current tick |

Steady-state `step` allocates no memory: all outputs are written into buffers owned by the engine or supplied by the caller.

## 6. Config handoff (flat integer array)

Python builds a sequence of 64-bit signed integers in this exact order. The resolved scenario is fully defaulted, so the native side needs no defaults.

| Words | Content |
| --- | --- |
| 0 | Config format version (1) |
| 1 | Layout id (0 = `default_workflow`) |
| 2 to 4 | horizon, arrival_permille, observation_level |
| 5 to 8 | seeds: world, events, sensor, controller |
| 9 to 11 | disruptions: warmup, cooldown, max_concurrent |
| 12 to 18 | rates_ppm for the seven types in index order |
| 19 to 46 | Bands for the seven types in index order, four words each: severity low, severity high, duration low, duration high |
| 47 | Number of scripted events N |
| 48 onward | N records of seven words: type index, target index, onset, duration, severity (-1 if none), agents bitmask (0 if none), reserved 0 |

Seeds fit in 63 bits. Any other length, out-of-range value or unknown id is rejected with `BAD_CONFIG`.

## 7. Native code rules (apply to all of `native/src` and `native/include`)

- Standard: C++20. No compiler extensions in headers. Warnings: `-Wall -Wextra -Wpedantic -Werror`.
- No floating-point types or operations anywhere in the engine. No `-ffast-math`, no `-march=native`, no intrinsics, no threads inside `step`.
- No `std::random_device`, `rand`, `<random>`, `time`, `<chrono>` clocks, or reads of the environment, files or locale. All randomness is `ff::draw` (the same keyed function as docs/07 section 2).
- No `unordered_map` or `unordered_set`, and no iteration whose order is not fixed by construction. Use fixed-size arrays and `std::array`; vectors only where a size bound is documented and reserved at creation.
- No global or static mutable state; engines are independent objects. The module must be usable from several engines in one process.
- Signed arithmetic must not overflow by construction; draws and hashing use `uint64_t` with explicit modular behavior. Use fixed-width integer types (`int32_t`, `int64_t`, `uint64_t`).
- No exception may cross the C ABI. The nanobind layer converts native error codes to Python exceptions (`ScenarioError`, `InjectionError`, `BackendError`).
- Memory: RAII only; no raw `new` or `delete` in the engine; the C ABI owns its handles through one create and one destroy function.
- Files stay under 500 lines; one responsibility per file. Public headers carry a short comment per function with units.
- A planted-defect test of the static audit (T-NAT-18) proves the audit works.

Allowed optimizations: fixed-size array state, structure-of-arrays where it helps, ring buffer for the observation history, lazy hashing, caching of derived masks within a tick, avoiding branches in hot loops, avoiding copies of output buffers. Anything that could change a result is not an optimization.

## 8. Layout of `native/`

```
native/
  CMakeLists.txt
  include/
    fleetforge_c.h          C ABI (section 9)
    fleetforge/engine.hpp   C++ engine facade
  src/
    rng.cpp  blake2b.cpp  sha256.cpp  canonical.cpp
    world.cpp  demand.cpp  belts.cpp  claw.cpp  amr.cpp  tick.cpp  masks.cpp  rewards.cpp
    schedule.cpp  overlays.cpp  injection.cpp
    observation.cpp  history.cpp
    snapshot.cpp  engine.cpp  c_api.cpp
  bindings/
    module.cpp              nanobind module `fleetforge._native`
  tests/
    check.hpp               tiny assertion harness (no external test framework)
    test_*.cpp              unit tests built into one runner executable
    c_smoke.c               pure C11 program using only fleetforge_c.h
```

Each source file implements the matching section of docs/04 to docs/06. The files above are a guide; the implementer may split further under the rules of section 7, but may not add dependencies.

## 9. C ABI

An opaque handle type `ff_sim`. Function names and semantics are fixed here; exact parameter lists are chosen by the implementer and fixed in the header. Every function returns a status code and never throws.

| Function | Semantics |
| --- | --- |
| `ff_abi_version`, `ff_versions` | ABI number; simulator, catalogue and schema version strings |
| `ff_create`, `ff_destroy` | Build from the flat config (section 6); free the handle |
| `ff_reset` | As reset |
| `ff_step` | Takes three int32 actions; fills caller-provided output buffers |
| `ff_observe`, `ff_masks` | Fill caller buffers for one agent |
| `ff_state` | Fill the documented int32 vector for the engine's layout |
| `ff_state_hash` | Write the 64-character hex hash plus terminator |
| `ff_canonical_json` | Write the canonical bytes to a caller buffer; report the required size when too small |
| `ff_event_count`, `ff_event_get` | Read the event table |
| `ff_inject` | As inject_event; reports the reason code on rejection |
| `ff_snapshot_size`, `ff_snapshot_save`, `ff_snapshot_load` | Opaque blob round trip |
| `ff_last_error` | Short message for the last failure on that handle |

Status codes: `FF_OK` 0, `FF_BAD_ARGUMENT` 1, `FF_BAD_CONFIG` 2, `FF_INJECTION_REJECTED` 3, `FF_BUFFER_TOO_SMALL` 4, `FF_INTERNAL` 5. The C++ facade, the nanobind module and the pure-C smoke test all use this API or the engine beneath it; the C smoke test uses only the header.

## 10. Python bridge

- `fleetforge.native` (Python module) imports the compiled `fleetforge._native` if present and exposes `available()`, `versions()` and `NativeEngine`, which implements the engine contract of section 5.
- Version handshake: `versions()` must equal the strings in `version.py`; otherwise the module is treated as unavailable with the reason recorded.
- Backend selection for `Simulator`, the CLI (`--backend`), the environment and server sessions: values `py`, `native`, `auto`. Precedence: explicit argument, then the environment variable `FLEETFORGE_BACKEND`, then `auto`. `auto` uses native when available and otherwise py. Requesting `native` when unavailable raises `BackendUnavailable` with the reason (missing module, version mismatch).
- Vectors cross the boundary as Python lists of ints in the core API (docs/09 section 2). A zero-copy NumPy path may be added only in the environment wrapper and must not change values.
- The Python path must keep working with the compiled module absent (invariant N4).

## 11. Build and tooling

| Item | Choice |
| --- | --- |
| Compiler | The system `g++` or `clang++` supporting C++20; a C compiler supporting C11 |
| Build system | CMake with Ninja (system or from PyPI) |
| Python binding | nanobind, installed from PyPI as a build requirement |
| Python packaging | scikit-build-core as the build backend from step 16, so the wheel contains the compiled module. If no compiler or CMake is available at install time, the pure-Python path must still install and run (set the CMake option `FLEETFORGE_NATIVE` off) |
| Targets | `fleetforge_core` (static library), `_native` (the module), `ff_tests` (unit test runner), `ff_c_smoke` (C program) |
| Sanitizers | CMake option `FLEETFORGE_SANITIZE` builds everything with address and undefined-behavior sanitizers |
| Flags | Release: `-O2` (no `-O3` tuning that could depend on the compiler for correctness; results are integers so any level must match); Debug: `-O0 -g` |
| Verification | Verify nanobind, scikit-build-core and CMake APIs against the installed versions (CLAUDE.md T3) |

Makefile targets added by this file are listed in docs/02 section 4.

## 12. Performance expectations

The gates are in docs/12 section 5. The aim of the native core is an engine-only rate at least two orders of magnitude above the Python core, and end-to-end speedup limited by the Python controllers and observation decoding. Native controllers and batched multi-episode stepping are roadmap items (docs/13), not part of Release 0.1.

## 13. Failure handling

If a native step cannot meet its gate after the failure protocol: the Python path stays the default, the step is reported `PASS WITH DEVIATIONS` or `BLOCKED`, and the release ships with `auto` selecting py when the module is unavailable. A native core that is not bit-exact is never enabled by default.
