---
name: ff-final-release
description: Use at step 22 of the FleetForge build. Runs the final sweep, verifies the seven user journeys, builds and installs the wheel in a clean environment, writes the product README, and delivers the final report.
---

# ff-final-release

The MVP is done only when a person can use it without touching code. Verify that literally; do not infer it from passing tests.

## Procedure

1. **Clean state.** `make clean`, then run `make all` from the start. Everything must pass. Run `make e2e`.
2. **Acceptance checklist.** Walk A1 to A10 in docs/12 section 6. Record evidence for each in `work/reports/step-16.md`.
3. **Seven journeys.** Execute J1 to J7 from docs/01 section 4 exactly as a user would, and record the commands, responses and results:
   - J1: `make setup`, `make demo`.
   - J2: start `fleetforge serve`, request the page and the scenario list; with a browser available, open the viewer and press play; otherwise exercise the WebSocket with the test client.
   - J3: take control of an AMR, inject a belt jam, save, and confirm the saved episode shows human-tagged actions and a human event.
   - J4: load the saved episode, fetch frames, run the replay check and a counterfactual.
   - J5: run the PettingZoo environment with valid random actions and read `state()`.
   - J6: open the episode tables with pyarrow, confirm columns, run `fleetforge validate --deep`.
   - J7: `make native`, `fleetforge bench`, `fleetforge demo --backend native` and `--backend py`; the chain digests must be equal. If the toolchain is absent, state that J7 was not verified and why.
4. **Packaging.** Build the wheel (with the native module). Create a fresh virtual environment outside the repository, install the wheel, run `fleetforge demo` and `fleetforge serve` (check that `/` serves the built frontend) and `fleetforge demo --backend native`. Confirm presets are packaged. Also verify the pure-Python path: install without the native module (`FLEETFORGE_NATIVE` off or the module hidden) and run the demo.
5. **Scope fence audit.** Grep `src/` and `frontend/src/` for each fence item in docs/01 section 3 and confirm nothing exists.
6. **Determinism and native audit.** Run skill `ff-determinism-guard` in full, including section D; run `make native-sanitize` and the equivalence sweep once more.
7. **Product README.** Write `README.md` at the repository root: what FleetForge is, install, the three-command quick start (`make setup`, `make demo`, `fleetforge serve`), the seven journeys in brief, the presets table, CLI summary, limits (synthetic assumptions, no builder, native core covers one episode at a time), the backend selector, measured speeds, and links to the specs. Do not copy spec contents; link them.
8. **Ledger.** `work/STATUS.md` final, `DECISIONS.md` and `BACKLOG.md` tidy. Every TODO in code has a backlog id. Tag the commit `v0.1.0`.
9. **Final report** with skill `ff-report`: the standard format plus how to run it in three commands, which journeys were verified and how, known limitations, and the five most valuable backlog items.

## Honesty rules

- If a journey or checklist item failed or was skipped, say so first, with the reason and the workaround.
- Never describe the viewer as visually verified unless a browser run happened.
- State the measured throughput and the machine it was measured on.
