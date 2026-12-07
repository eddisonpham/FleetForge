---
name: ff-github-hygiene
description: Use before any commit, push or release, and whenever README.md, .gitignore or repository metadata changes. Keeps the GitHub repository clean, correctly attributed and easy to clone and run.
---

# GitHub hygiene

A repository is part of the product. This skill keeps it clean, attributable and runnable
from a fresh clone. It applies to every commit and to the documentation a stranger reads first.

## 1. Attribution

- Commits belong to the repository owner, not to a tool. Use the identity already configured
  for this repository (`git config user.name` / `user.email`). Never add a co-author, a
  "generated with" footer, or any other AI attribution unless the owner explicitly asks.
- If an instruction file (CLAUDE.md, AGENTS.md, README) forbids attribution trailers, the
  commit message ends at its own last line: no footer, no `Co-Authored-By`.
- Before the first commit, confirm the identity:

```bash
git config user.name && git config user.email
```

- Never commit credentials, tokens, signing keys or `.env` files, and never rewrite or force
  push published history.

## 2. Commit shape

- One logical change per commit. A change and the tests that prove it belong together.
- Commit only a green tree: the checks in section 4 pass on the files being committed.
- Message: imperative subject under ~72 characters, then a short body saying **why** if the
  reason is not obvious. No ticket-less "fixes", no "wip".
- Stage deliberately (`git add <paths>`), then `git diff --cached` before committing. Never
  `git add -A` on a tree with unrelated edits.
- Keep generated output out of the index: builds, caches, episode folders, screenshots that
  are not documentation.

## 3. README.md

The README answers, in this order and without filler:

1. What the project is, in one sentence.
2. How to run it, in the fewest commands that actually work from a fresh clone.
3. What the main commands are (a compact table beats prose).
4. Where output data lands and what the files mean.
5. How to run the checks.
6. Known limitations, honestly stated.

Rules:

- No badges that are not maintained, no roadmap fiction, no marketing adjectives.
- Every command shown is copy-pasteable and has been run on a clean checkout.
- Anything longer than a screen belongs in `docs/`, linked from the README.
- If the product needs a build step before it runs, either automate it or commit the artifact
  and say so.

## 4. .gitignore

- Ignore by category: language caches, virtualenvs, dependencies, build output, test output,
  local data, editor and OS files.
- Keep lockfiles (`uv.lock`, `package-lock.json`) **in** the repository; they make installs
  reproducible.
- Never ignore a file the product needs at runtime (packaged data, scenario presets, static
  assets that are committed on purpose). If such a file is ignored, the clone is broken.
- Re-check with `git status --ignored` before releasing; delete stale rules.
- Never ignore the tests, the docs, the licence or the CI configuration.

## 5. Repository metadata

- `LICENSE` matches `pyproject.toml` / `package.json`.
- `README.md`, `docs/` and `work/STATUS.md` agree on the current version and state.
- A fresh clone works: `git clone <url> /tmp/check && cd /tmp/check` and run the README's
  quick start. Anything that fails is a repository bug, not a user error.
- Review `git log --oneline -20` before pushing: messages readable, no secrets, no noise.

## 6. Release checklist

- [ ] `git status` clean, no ignored file needed at runtime.
- [ ] Full check suite green on the committed tree.
- [ ] README quick start verified from a clean clone.
- [ ] Version bumped in one place and referenced everywhere else.
- [ ] Changelog or release note states what changed and what is still missing.
- [ ] Tag and push only when the owner asked for a release.
