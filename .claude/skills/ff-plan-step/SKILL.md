---
name: ff-plan-step
description: Use to PLAN and THINK before implementing a FleetForge step. Produces work/briefs/step-NN.md from the template and runs a pre-mortem covering ambiguity, determinism, leakage, scope creep and performance.
---

# ff-plan-step: PLAN and THINK

A step brief is short, specific and written before any code. It is the contract you will be validated against.

## Procedure

1. Copy `templates/STEP_BRIEF.md` to `work/briefs/step-NN.md`.
2. **Goal.** One sentence from the step card in docs/11.
3. **Spec sections.** List the exact files and sections. Copy the constants and formulas you will rely on into the brief, with their source. This catches misreads early.
4. **Files and interfaces.** List every file to create or change with one line of responsibility. Name public functions and data shapes in prose. Check each against the import rules in docs/03 section 1.
5. **Tests first.** List the test IDs from docs/12 for this step. For each, state the situation, the action and the exact expected result (tick numbers, counter values). If you cannot state an exact expected result from the spec, the spec is ambiguous; resolve it now.
6. **Pre-mortem.** Answer each prompt in the brief with specifics:
   - What in the spec could be read two ways? Which reading do the tests and neighboring specs support? Decide, and log a decision if the choice is not forced.
   - Where can nondeterminism enter (iteration order, floats, global state, hashing)? Name the guard.
   - Where could ground truth leak to an agent or controller?
   - What tempting extras sit nearby? Send each to `work/BACKLOG.md` now (skill `ff-scope-guard`).
   - What is the slowest part of this step at runtime? Is it on the hot path (per tick)?
   - What is the most likely way this step goes wrong, and what early signal would show it?
7. **Order of work.** Break the step into increments of at most about 150 lines of production code, each ending with a passing test run.
8. **Gate and fallback.** Copy them verbatim from docs/11.
9. Update `work/STATUS.md` phase to PLAN done.

## Quality bar for a brief

- Every constant has a source.
- Every test has a concrete expected value.
- No "TBD". Unknowns are resolved or logged as decisions.
- It fits on about one page.

## Anti-patterns

- Writing the brief after the code.
- Copying the step card without checking the spec sections it points to.
- Deferring ambiguity to "see what the tests say".
