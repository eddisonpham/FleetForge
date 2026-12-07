---
name: ff-start-session
description: Use at the start of every session and before every step of the FleetForge build. Orients from work/STATUS.md, proves the tree is green, picks the next step, and safely resumes after an interruption.
---

# ff-start-session: ORIENT

Run this before PLAN. The goal is to know exactly where the build stands and to refuse to build on a red tree.

## Procedure

1. Read `CLAUDE.md` sections 2 and 3 if you have not in this session.
2. If `work/STATUS.md` does not exist, this is a fresh start: the next step is Step 00. Skip to step 6.
3. Read `work/STATUS.md`, the last report in `work/reports/`, and the last five entries in `work/DECISIONS.md`.
4. Run `git status` and `git log --oneline -5`.
   - Uncommitted changes exist: they belong to a step that was interrupted. Read the diff. If the step's brief exists in `work/briefs/`, continue that step from where it stopped. If no brief exists, write one (skill `ff-plan-step`) that matches what the diff does, then continue.
   - Never run `git reset --hard` or `git checkout .` on work you did not make in this session without reading what you are discarding.
5. Prove the tree is green: `make check` then `make test-fast`; from step 16 also `make native-test` when the toolchain exists. If either fails, fixing it is the next task, ahead of any step. Use skill `ff-debug`.
6. Open `docs/11-implementation-plan.md`, find the next step card, and read every spec section it names.
7. Update `work/STATUS.md`: current step, phase ORIENT done, tree state.

## Output

One line to yourself (and into STATUS): "Next: Step NN <title>. Tree green: <tests passed/total>. Specs read: <files>."

## Anti-patterns

- Starting a step without reading the spec sections it names.
- Skipping `make test-fast` because "nothing changed".
- Treating an interrupted step's half-written code as finished.
