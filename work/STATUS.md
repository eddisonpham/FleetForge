# STATUS

Last updated: 2026-12-07, post-release viewer refresh (clean theme, plant environments, run drawer) + native toolchain check

## Current position
- Current step: 22 Final sweep and handoff — complete; viewer refresh (D-014) complete
- Tree state: green (`ruff`, `ruff format --check`, `mypy`, 264 Python tests, 17 viewer tests, 2 e2e pass). Viewer: six plant environments, example-run drawer, and per-run vehicle designs reviewed in `work/screenshots/env-*.png` and `drawer.png`.
- Native core: toolchain now confirmed working (MSVC 2022 Build Tools, Windows SDK 10.0.26100,
  CMake 4.1.3, Ninja 1.13.2) after the D-011 check missed the Visual Studio installation.
  D-015 supersedes that environment reason; no native sources exist yet, so the backend is py.

## Step ledger
| Step | Title | Result | Report |
| --- | --- | --- | --- |
| 00 | Bootstrap | PASS | work/reports/step-00-05.md |
| 01 | Scenario and catalogue | PASS | work/reports/step-00-05.md |
| 02 | Keyed RNG | PASS | work/reports/step-00-05.md |
| 03 | World state, hash, snapshot | PASS | work/reports/step-00-05.md |
| 04 | Demand, belts, boxes | PASS | work/reports/step-00-05.md |
| 05 | Claw | PASS | work/reports/step-00-05.md |
| 06 | AMRs | PASS | work/reports/step-06-10.md |
| 07 | Tick assembly, masks, rewards | PASS | work/reports/step-06-10.md |
| 08 | Observations | PASS | work/reports/step-06-10.md |
| 09 | Disruptions | PASS | work/reports/step-06-10.md |
| 10 | Controllers | PASS | work/reports/step-06-10.md |
| 11 | Recorder and validators | PASS | work/reports/step-11-14.md |
| 12 | Replay and counterfactual | PASS | work/reports/step-11-14.md |
| 13 | PettingZoo and CLI | PASS | work/reports/step-11-14.md |
| 14 | Throughput | PASS | work/reports/step-11-14.md |
| 15 | Server and viewer | PASS | work/reports/step-15.md |
| 16 | Native toolchain and bridge | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 17 | Native foundations | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 18 | Native rules | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 19 | Native observations and disruptions | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 20 | Backend integration | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 21 | C ABI, sanitizers, performance | BLOCKED (D-011) | work/reports/step-16-21-native.md |
| 22 | Final sweep and handoff | PASS WITH DEVIATIONS | work/reports/step-22.md |

## Last gate results
- `uv run ruff check src tests` — All checks passed
- `uv run ruff format --check src tests` — 94 files already formatted
- `uv run mypy` — Success: no issues found in 72 source files
- `uv run pytest` — 262 passed in 24.49s (includes the Playwright e2e)
- `cd frontend && npx vitest run` — 12 passed; `npx tsc --noEmit` clean
- `uv run fleetforge bench` — 7,782 ticks/s (no recording); 2,742 ticks/s recording
- Golden traces: 14 files, all reproduce (digest, counters, 100-tick samples)

## Next action
Steps 16-21 (native core) can now be built with the confirmed toolchain: CMake + Ninja +
`cl.exe` from `C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools`. Post-MVP work is
listed in work/BACKLOG.md.
