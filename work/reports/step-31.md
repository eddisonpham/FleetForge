STEP 31: Controller liveness on every plant: PASS

Delivered:
- Every navigating controller now keeps every plant moving, not just `dispatch`: `fixed_roles`,
  `greedy_nearest` and `recovery_aware` went from 0 deliveries in 400 ticks to 31 on all nine
  plants and on the default floor, with zero blocked moves and zero frozen carriers.
- The fix is structural, not per-plant: a shared three-tick stall breaker, a crew-capacity rule
  (`WORK_CELLS = 2`), and always-available pickup candidates so an idle crew splits instead of
  queueing at one cell.
- Engineering tooling: a GitHub Actions workflow (Python + viewer), a `make hook` pre-commit gate,
  and `make check` now lints and format-checks `scripts/` as well.

Evidence:
- `uv run python scripts/diagnose.py --controllers dispatch,fixed_roles,greedy_nearest,recovery_aware --ticks 400`
  - before: 0 deliveries for fixed_roles / greedy_nearest / recovery_aware on every plant
  - after: 31 deliveries per plant for all four controllers, `blocked 0`, `frozen 0`
- `uv run pytest` - 383 passed in 48.32s (was 320; +63 liveness cases from T-CTL-7)
- `uv run ruff check src tests scripts` - All checks passed
- `uv run ruff format --check src tests scripts` - 109 files already formatted
- `uv run mypy` - Success: no issues found in 75 source files
- `scripts/make_goldens.py --force`: 14 traces written, 5 files changed in git
  - nominal_greedy_nearest, nominal_recovery_aware: 0 -> 51 deliveries per 600 ticks
  - single_demand / compound_amr_demand / shifted_severe fixed_roles: same counters (54/54/57),
    different trajectories because the two AMRs now sidestep instead of standing still

Decisions:
- D-033: every navigating controller breaks stalls and honours crew capacity; five goldens were
  regenerated deliberately (no hand edits, no other trace moved).

Risks/debt:
- Extra AMRs still park on a single-station plant (backlog B-008, needs B-005 multi-line plants).
- Recording still hashes twice per tick and re-validates every episode (backlog B-009).
- The native C++20 core remains unbuilt (D-011 / D-015); the backend stays `py`.

Next: step 32: one state hash per tick and optional shallow validation (B-009), then the viewer
renderer split (B-006).
