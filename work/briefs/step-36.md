# Step brief: Step 36: Native toolchain and bridge

## Goal
A compiled `fleetforge._native` module builds from `native/` on this machine, reports its versions,
and the Python path still runs with the module absent. No simulation rules are ported yet.

## Spec sections to follow
- docs/15 sections 1, 2, 7, 10, 11; docs/02 sections 2 and 4; docs/11 step 16.
- docs/15 section 7: C++20, integers only, no unordered containers, no hidden time or randomness,
  no global mutable state, no exception across the C ABI, files under 500 lines.
- docs/15 section 10: backend order is explicit argument, then `FLEETFORGE_BACKEND`, then `auto`.
  `auto` picks native only after the step 20 sweep; until then `auto` resolves to `py`.

## Toolchain check (measured on this host, 2026-12-12)
| Tool | Version | Path |
| --- | --- | --- |
| CMake | 4.1.3 | on PATH |
| Ninja | 1.13.2 | `.venv/Scripts/ninja.exe` (PyPI `ninja`, so CMake can use it without a system install) |
| MSVC C++ | 19.44 / 14.44.35207 | `C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools`, `vcvars64.bat` present |
| nanobind | 3.1.0 | `.venv` |
| Python | 3.13.12 (Anaconda) | docs/02 says 3.12; 3.13 is what `uv run` uses here, so record it and keep 3.12 syntax |

`cl.exe` is not on PATH outside a developer prompt. Every native target must call `vcvars64.bat`
first, or CMake must be given the generator through `CMAKE_CXX_COMPILER`. This is a build-script
concern, not a code concern.

## Files to create or change
- `native/CMakeLists.txt` — targets `fleetforge_core`, `_native`, `ff_tests`, `ff_c_smoke`;
  options `FLEETFORGE_NATIVE` and `FLEETFORGE_SANITIZE`.
- `native/include/fleetforge/engine.hpp` — the engine facade declaration only.
- `native/src/engine.cpp` — constructor, version strings, no rules yet.
- `native/src/c_api.cpp`, `native/include/fleetforge_c.h` — status codes, create/destroy, versions.
- `native/bindings/module.cpp` — nanobind module `fleetforge._native` exposing `versions()`.
- `native/tests/check.hpp`, `native/tests/test_versions.cpp` — the assertion harness and one test.
- `src/fleetforge/native/bridge.py` — `available()`, `versions()`, handshake, `BackendUnavailable`.
- `src/fleetforge/sim/simulator.py` — accept `backend`, resolve it, but only `py` satisfies it.
- `pyproject.toml` — scikit-build-core backend with a pure-Python fallback.
- `Makefile` — `native`, `native-test`, `native-sanitize`.
- `tests/unit/test_native_bridge.py`, `tests/contract/test_native_audit.py` — T-NAT-1, T-NAT-18.
- `tests/contract/test_arch.py` — layer 7b in the import rule.

## Interfaces
- `fleetforge._native.versions() -> dict[str, str]` with `simulator`, `catalogue`, `schema`, `abi`.
- `fleetforge.native.available() -> bool`, `versions() -> dict[str, str] | None`,
  `resolve_backend(requested: str, available: bool) -> str`.
- `BackendUnavailable(FleetForgeError)` with a `reason` attribute.
- C ABI constants: `FF_OK` 0, `FF_BAD_ARGUMENT` 1, `FF_BAD_CONFIG` 2, `FF_INJECTION_REJECTED` 3,
  `FF_BUFFER_TOO_SMALL` 4, `FF_INTERNAL` 5.

## Tests to write first
- T-NAT-1: `available()` is false when the module is missing, the handshake rejects a version
  mismatch, and `resolve_backend` follows the documented order for all three values.
- T-NAT-18: the static audit finds a forbidden construct in a planted string (float, `<random>`,
  `std::unordered_map`, `std::chrono`) and reports nothing on the real `native/` tree.
- T-ARCH-1: `fleetforge.native` may import only catalogue, scenario, the standard library and
  `fleetforge._native`.
- Round trip: `NativeEngine` constructed with a flat config returns the same version strings as
  `version.py`.

## Pre-mortem
- **Ambiguities:** docs/15 section 11 lets the implementer choose the build backend; scikit-build-core
  is named, so use it. Python 3.13 is installed against a 3.12 spec: keep 3.12 syntax and note it.
- **Determinism hazards:** none in this step; the engine has no state. Keep all integers anyway.
- **Privilege or leakage hazards:** none; the module exposes versions only.
- **Scope creep:** do not port rules, observations or the event schedule. Do not add a second
  binding language. Do not start GPU work.
- **Performance:** irrelevant here; do not optimize.
- **What most likely goes wrong:** CMake cannot find a compiler because `cl.exe` is not on PATH,
  or the wheel build tries to compile on a machine without a compiler. Signal: `cmake` reports
  "no CMAKE_CXX_COMPILER". Response: run the build through `vcvars64.bat`, and keep
  `FLEETFORGE_NATIVE=OFF` as the pure-Python install path.

## Gate
- Build with the MSVC environment loaded:
  `cmd /c ""...\vcvars64.bat" && cmake -S native -B native/build -G Ninja -DFLEETFORGE_NATIVE=ON && cmake --build native/build"`.
- `cmake --build native/build --target ff_tests && native/build/ff_tests.exe` passes.
- `uv run pytest tests/contract/test_native_audit.py tests/unit/test_native_bridge.py -q` passes.
- `FLEETFORGE_BACKEND=py uv run pytest -q -p no:cacheprovider` passes, unchanged.
- `uv run ruff check src tests scripts`, `uv run ruff format --check src tests scripts`,
  `uv run mypy` clean.
- Report the compiler, CMake, ninja and nanobind versions as measured.

## Fallback
If no C++20 compiler can be used, write a decision entry, mark steps 35 to 40 `BLOCKED` with the
reason, keep `auto` on `py`, and continue with Python-only work. Never fake a native path.
