# Step 36: Native toolchain and bridge

Result: **PASS**

## Delivered

- `native/` is a CMake project that builds five targets with warnings as errors:
  `fleetforge_core` (static engine), `fleetforge_c` (C ABI), `_native` (nanobind module),
  `ff_tests` (C++ unit tests) and `ff_c_smoke` (plain C11).
- `fleetforge._native.versions()` reports `simulator`, `catalogue`, `schema` and `abi`; the Python
  bridge checks all four and refuses the module on any mismatch. The module is loaded from an
  ordinary import first, then from `native/build`, so no build artefact sits in the source tree.
- `ENGINE_READY` is false: `auto` resolves to `py` and an explicit `native` request raises
  `BackendUnavailable` with the reason. `scripts/build_native.py` loads `vcvars64.bat` through
  `vswhere` and drives CMake and Ninja in one shell.
- A static audit (`fleetforge.native.audit`) rejects floats, `<random>`, unordered containers,
  `std::chrono`, `std::thread` and `std::map`/`std::set` in `native/{src,include,bindings}`.

## Evidence

```
$ uv run python scripts/build_native.py --test
** Visual Studio 2026 Developer Command Prompt v18.5.2
-- Configuring done (0.2s)
[5/7] Linking CXX executable ff_tests.exe
[7/7] Linking CXX shared module _native.cp313-win_amd64.pyd
1/2 Test #1: ff_tests .........................   Passed    0.02 sec
2/2 Test #2: ff_c_smoke .......................   Passed    0.02 sec
100% tests passed, 0 tests failed out of 2
native build: ok
```

```
$ uv run python -c "from fleetforge.native import bridge; ..."
available True
reason
versions {'simulator': '0.1.0', 'catalogue': '1.0.0', 'schema': '1', 'abi': '1'}
auto -> py
```

Measured toolchain: CMake 4.1.3, Ninja 1.13.2 (`.venv/Scripts/ninja.exe`), MSVC 19.50 /
14.50.35717 from Visual Studio 2026 BuildTools 18.5.2, nanobind 3.1.0, Python 3.13.12.

Gates: `uv run pytest -p no:cacheprovider` 409 passed (18 new) at the time of this step;
`ruff check`, `ruff format --check` and `mypy` clean; `FLEETFORGE_BACKEND=py` untouched.

## Decisions

- D-039: native build shape, four-key handshake, build-folder loading, `auto` held on `py`,
  packaging stays hatchling.

## Risks and debt

- The engine has no rules yet; steps 17 to 20 must port them before `ENGINE_READY` may turn on.
- The wheel does not contain the compiled module (packaging decision deferred, D-039).
- `scripts/build_native.py` finds MSVC through `vswhere`; a host with a compiler on PATH but no
  Visual Studio has no covered path yet.

## Next

Step 37: make the event target space follow the layout.
