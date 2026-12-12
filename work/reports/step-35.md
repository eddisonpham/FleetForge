STEP 35: The floor builder paints up to four conveyor lines: PASS
Delivered:
- The builder has four conveyor tools instead of two. A painter can chain up to four lines of up
  to five cells, and the start button sends all of them in one layout document as
  `belt_0..belt_3` with `receives_from` links.
- The document is one lane: one infeed pickup and one load cell on the first line. Later lines
  only receive hand-offs, which matches the lane rule of docs/08.
- The builder refuses a gap (conveyor 2 before conveyor 3), a broken hand-off, an over-long line,
  and a load cell that does not touch the first line.

Evidence:
- `uv run pytest -p no:cacheprovider` -> 391 passed in 49.20 s. New test
  `test_builder_document_with_three_lines` parses a three-line document and builds three belts
  with 5, 3 and 2 slots.
- `cd frontend && npx tsc --noEmit` clean; `npx vitest run` 25 passed (4 new builder tests);
  `npm run build` and `scripts/copy_frontend.py` clean; the full suite still runs the Playwright
  e2e against the new bundle.
- `uv run ruff check` / `ruff format --check` clean (111 files); `uv run mypy` clean (77 files).

Decisions:
- D-036: the builder paints up to four chained lines, but keeps one supply lane, because a lane
  needs its own pickup cell next to the infeed buffer and the builder has one infeed pick tool.

Risks/debt:
- The builder cannot paint a second lane, so a self-built floor still employs only two AMRs.
- Conveyor faults still address only the first and last line; `work/briefs/step-37.md` holds the
  design for per-line faults.

Next: step 36: native toolchain and bridge (`work/briefs/step-36.md`). Toolchain measured:
CMake 4.1.3, Ninja 1.13.2 from PyPI, MSVC 14.44.35207, nanobind 3.1.0, Python 3.13.12.
