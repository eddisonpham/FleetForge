# 02. Tech stack

Rule: use exactly these choices. A substitution needs a decision entry (`work/DECISIONS.md`) stating why the listed choice failed. Version policy: take the latest stable release available at build time, record it in the lockfile, and verify any API you use against the installed version (CLAUDE.md T3).

## 1. Languages and runtimes

| Layer | Choice | Why |
| --- | --- | --- |
| Core, controllers, recording, server, CLI | Python 3.12 (3.11 minimum) | Readable, testable, and the ecosystem of PettingZoo, Parquet and web tools is mature |
| Frontend | TypeScript on Node 20 LTS or newer | Typed browser code with Vite and Three.js |
| Native core | C++20 (g++ or clang++), plus a C11 header and smoke test | Speed with bit-exact determinism; specified in docs/15 |

## 2. Python dependencies (allow-list)

| Purpose | Package | Notes |
| --- | --- | --- |
| Environment and lockfile | uv | `uv sync`, `uv lock`, `uv run`. If uv is unavailable, fall back to venv plus pip and log it |
| Scenario models and validation | pydantic v2 | Strict mode on; models are frozen |
| Scenario files | PyYAML | Safe load only |
| CLI | typer | Subcommands per docs/09 |
| Tables | pyarrow | Parquet read and write. No pandas in `src/` (allowed in tests and docs examples) |
| Arrays | numpy | Only in the PettingZoo wrapper and arrays handed to users |
| Environment API | pettingzoo and gymnasium | Parallel API. Verify the installed version's interface and its `parallel_api_test` |
| Server | fastapi, uvicorn (with standard extras) | WebSocket support comes with the standard extras |
| Tests | pytest, pytest-timeout, hypothesis, httpx | httpx for the FastAPI test client |
| Quality | ruff, mypy | `make check` runs both |
| Optional e2e | playwright (Python) | Used only if a Chromium build is installable. See docs/12 for the fallback |

No other runtime dependency may be added to `src/`. Dev-only additions need a decision entry.

### Native build requirements (build time only, from step 16)

| Purpose | Choice | Notes |
| --- | --- | --- |
| Compiler | system g++ or clang++ with C++20; a C compiler with C11 | Verify with the compiler's version output at step 16 |
| Build tool | cmake and ninja | System packages or PyPI wheels |
| Python binding | nanobind | PyPI; a build requirement |
| Python build backend | scikit-build-core | Replaces the earlier backend at step 16; see docs/15 section 11 |

The native engine itself has no third-party C++ dependencies: no Boost, no test framework, no JSON library (docs/15 section 7).

## 3. Frontend dependencies (allow-list)

| Purpose | Package |
| --- | --- |
| Bundler and dev server | vite |
| Language | typescript |
| 3D rendering | three and @types/three |
| Unit tests | vitest (with jsdom only if a test needs a DOM) |

No UI framework. No CSS framework. Plain TypeScript modules, DOM for panels, one canvas for the scene. Package manager: npm with a committed lockfile.

## 4. Project tooling

| Concern | Choice |
| --- | --- |
| Build orchestration | `Makefile` with the targets below |
| Packaging | `pyproject.toml` with a `src/` layout; console script `fleetforge`; the built frontend is copied into `src/fleetforge/server/static/` and shipped in the wheel; from step 16 the wheel also contains the compiled native module (docs/15 section 11) |
| Lint and format | ruff (lint and format) with line length 100 |
| Types | mypy strict for `src/fleetforge/` except `server/` and `cli.py`, which use the standard mode |
| Version control | git, initialized at step 0 |
| Ignore file | `.gitignore` covering `.venv/`, `node_modules/`, `runs/`, `dist/`, `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/` |

### Makefile contract

| Target | Does |
| --- | --- |
| `setup` | Create the environment, install Python and Node dependencies |
| `check` | ruff lint, ruff format check, mypy |
| `test-fast` | All Python tests except those marked slow or e2e |
| `test` | All Python tests including slow; then frontend unit tests |
| `bench` | Throughput benchmark on the Python core; prints ticks per second. From step 21 it also benchmarks the native backend when available |
| `native` | Build the native module and install it in place. If no usable toolchain exists, print a clear message and exit 0 (the Python path keeps working) |
| `native-test` | C++ unit tests, the pure-C smoke test, and the Python tests marked `native` |
| `native-sanitize` | Build with address and undefined-behavior sanitizers and run the C++ unit tests and a short episode |
| `frontend` | Build the frontend and copy it into the server static folder |
| `frontend-test` | Frontend unit tests and type check |
| `serve` | Run the server on 127.0.0.1 with the built frontend |
| `demo` | Run the nominal demo episode, deep-validate it, print the summary |
| `e2e` | Browser smoke test if a browser is available; otherwise print a clear skip message and exit 0 |
| `all` | setup, check, test, native, native-test, frontend, demo |
| `clean` | Remove build outputs, native build directories and caches (never `runs/` unless `clean-runs` is called) |

## 5. Platform and performance

- Supported: Linux and macOS, x86-64 and arm64. Windows is untested and out of scope.
- The reference core is pure Python with integer state (docs/04, docs/07); the native C++ core (docs/15) reproduces it bit for bit. Throughput gates are in docs/12.
- Simulation speed is never allowed to compromise determinism. Optimization is confined to the native core (steps 16 to 21), and the Python reference stays readable.

## 6. Configuration and paths

| Item | Default |
| --- | --- |
| Scenario presets | `scenarios/*.yaml` at the repository root, also packaged |
| Run output | `runs/<episode_id>/` (override with `--out`) |
| Server address | `127.0.0.1:8000` (override with `--host`, `--port`) |
| Environment variables | None required. `FLEETFORGE_RUNS_DIR` may override the run folder; `FLEETFORGE_BACKEND` (`py`, `native`, `auto`) selects the simulation backend (docs/15 section 10) |
