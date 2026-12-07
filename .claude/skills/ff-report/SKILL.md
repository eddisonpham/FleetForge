---
name: ff-report
description: Use at the end of every FleetForge step to write the step report, update the ledger, commit, and send the short user-facing report in the fixed format. Also used for the final report.
---

# ff-report: REPORT

The user is not watching. The report is how they learn what happened, so make it accurate, short and checkable.

## Procedure

1. Copy `templates/REPORT.md` to `work/reports/step-NN.md` and fill every field from the real evidence gathered in VALIDATE.
2. Update `work/STATUS.md`: ledger row to the verdict, last gate results, next action, tree state green.
3. Make sure `work/DECISIONS.md` and `work/BACKLOG.md` are current.
4. Commit: `git add -A` (after checking `git status` for stray files) and `git commit -m "step NN: <title>"`. Verdict-less commits (red tree) are not allowed.
5. Send the user the short report below as your message for the step.

## User-facing format

```
STEP NN: <title>: PASS | PASS WITH DEVIATIONS | BLOCKED
Delivered:   up to 3 bullets, user-visible effect first
Evidence:    gate commands and the key numbers (tests passed/total, ticks/s, hashes matched)
Decisions:   D-ids and one line each, or "none"
Risks/debt:  up to 3 bullets, or "none"
Next:        step NN+1: <title>
```

## Writing rules

- Lead with what now works for a person, not with file names.
- Numbers come from real output. Never round up a result or describe a skipped test as passing.
- Deviations and blockers are stated plainly in the first lines, never buried.
- No narration of effort ("I spent a long time"). No recap of the steps taken.
- Keep it under about 15 lines. Details live in `work/reports/step-NN.md`.

## Final report (step 22)

Use the same format, then add: how to run it in three commands; the seven journeys and whether each was verified; the measured native versus Python throughput and the machine; known limitations; the top five backlog items with sizes.
