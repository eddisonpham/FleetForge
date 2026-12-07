---
name: ff-scope-guard
description: Use whenever a feature idea, extra option, refactor, or optimization outside the current FleetForge step comes up. Decides build-now versus backlog and records the idea so the MVP stays small and finishes.
---

# ff-scope-guard

The MVP's value is that it ships complete. Scope creep is the main risk to that. This skill is a decision tree you apply in seconds.

## Decision tree

1. Is it required by the current step card in docs/11, or by a test ID listed for the step? **Yes: build it.**
2. Is it required to meet a capability C1 to C13 in docs/01 section 2, or a journey J1 to J7? If it is not already covered by a step, note the gap in `work/DECISIONS.md` and add the smallest implementation to the earliest step that can host it. **Build it, but log it.**
3. Is it on the fence list of docs/01 section 3? **Never build it.** Log it in the backlog.
4. Otherwise, it is an extra. **Backlog it.** Do not build it, even if small, even if tempting, even "behind a flag".

## Red-flag thoughts

"while I'm here", "it would be easy to add", "users will surely want", "for completeness", "just in case", "this would make later steps easier" (unless the later step's card says so), "a quick helper for future use".

## Backlog entry

Add to `work/BACKLOG.md` using the entry format: id, where found, description, roadmap match from docs/13 (or "new"), size. One or two lines. Then continue with the step.

## Refactors and optimizations

- Cleanup that is needed for the current step's gate: allowed, keep it inside the step.
- Cleanup for taste: backlog.
- Performance work: Python-core optimization at step 14 only; native optimization at step 21 only. Before that, only if a gate fails because of it. Otherwise backlog.
- Extra languages or bindings (Rust, WebAssembly), native controllers, batched or multithreaded stepping: backlog (docs/13).

## Dependencies

Only the allow-list in docs/02. A new package needs a decision entry stating why none of the allowed ones can do the job.

## Telling the user

Out-of-scope items appear only as a line in the step report's "Risks/debt" or, for the top few, in the final report's backlog list. Do not ask the user for permission; the fence is already their decision.
