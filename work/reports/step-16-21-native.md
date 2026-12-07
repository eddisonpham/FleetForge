# Steps 16–21: native core

STEP 16–21: Native C++20 core: BLOCKED

Delivered:
- `scripts/build_native.py` (the entry point `make native` already called) with a real
  toolchain probe, the docs/15 gate names (`--test`, `--sanitize`), and an honest fallback
  message when the native build cannot run.
- `fleetforge.native` backend resolution stays in place: `py` always works, `native` raises
  `BackendUnavailable`, `auto` resolves to `py`.

Evidence:
- Toolchain probe on this host: clang++ and cmake present; ninja, make and a C/C++ link driver
  absent; `native/` sources not written.
- `uv run python scripts/build_native.py` prints the probe and the fallback, exit 0.
- `uv run pytest` with `FLEETFORGE_BACKEND=py` — 262 passed; the Python path is independent.
- The native performance comparison and J7 (backend switch) are **not verified** and are
  reported as such.

Decisions: D-011.
Risks/debt: no bit-exact native engine, no C ABI, no sanitizer evidence. Top backlog item B-002
follows from this.
Next: step 22.
