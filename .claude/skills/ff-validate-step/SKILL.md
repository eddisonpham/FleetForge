---
name: ff-validate-step
description: Use to VALIDATE a finished FleetForge step. Runs the gate exactly as written, the regression set, a sabotage check on new tests, scope and determinism checks, and decides PASS, PASS WITH DEVIATIONS or BLOCKED with real evidence.
---

# ff-validate-step: VALIDATE

You are grading your own work, so be adversarial and literal. Evidence beats confidence.

## Procedure

1. **Gate.** Run the exact commands in the step card (docs/11) and capture the real output. A gate is passed only when every command exits 0 and every numerical bar is met.
2. **Regression set** (docs/12 section 3): `make check`, `make test-fast`, the golden trace test, the double-run determinism test, and from step 18 `make native-test` plus the cross-backend checks that exist. Failures in earlier steps' tests are regressions: fix before continuing.
3. **Sabotage check.** For each new contract test, temporarily break the rule it covers (for native tests, break the C++ and rebuild) (flip a comparison, change a constant, reorder two lines), run the test, confirm it fails, then restore the code exactly (`git diff` must show no sabotage left). If a test still passes under sabotage, it proves nothing: strengthen it.
4. **Scope check.** Compare `git diff --stat` against the brief's file list. Every extra file or feature is either justified by the spec or removed to the backlog.
5. **Determinism check** for any step touching the core or `native/`: run skill `ff-determinism-guard` (include its native audit from step 16).
6. **Spec conformance sweep.** Re-read the step's spec sections and tick off each rule against the code and tests. Look specifically for rules without a test.
7. **Docs and ledger.** Confirm `work/DECISIONS.md` has an entry for every deviation, and any spec clarification you made is written into the relevant spec file as a short note.
8. **Verdict.**
   - PASS: gate met, regression clean, no unlogged deviations.
   - PASS WITH DEVIATIONS: gate met, but a logged decision departs from a spec or a fallback was used. List each.
   - BLOCKED: gate not met after the failure protocol. State the cause, what was tried, and the simplest spec-compliant alternative that was implemented.

## Evidence format (feeds ff-report)

For each command: the command, the result line copied from real output (for example "142 passed in 8.31s"), and any measured number. If you did not run it, you cannot cite it.

## Anti-patterns

- Declaring victory from a green unit test of the new module without running the regression set.
- Skipping the sabotage check "because the test is obviously right".
- Quoting numbers from memory or from an earlier run.
- Treating a skipped or xfailed test as a pass.
