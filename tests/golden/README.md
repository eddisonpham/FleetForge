# Golden traces

Each file is a committed reference run of the Python reference core: the scenario, seeds,
controller, tick count, final chain digest, final counters, and the state hash every 100 ticks.
A golden is the contract any other implementation (the native core) must reproduce.

## What is covered

| Trace | Scenario | Controller |
| --- | --- | --- |
| `nominal_scripted` | nominal | fixed action plan (`scripted_plan`) |
| `nominal_fixed_roles` | nominal | fixed_roles |
| `nominal_greedy_nearest` | nominal | greedy_nearest |
| `nominal_recovery_aware` | nominal | recovery_aware |
| `nominal_random_valid` | nominal | random_valid |
| `<preset>_fixed_roles` | each of the nine other presets | fixed_roles |

## Regenerating

Creating a trace is not an update; changing one is (docs/07 section 9). To add missing traces:

```bash
uv run python scripts/make_goldens.py
```

To overwrite existing traces, first add a decision entry in `work/DECISIONS.md` stating the
reason, then run:

```bash
uv run python scripts/make_goldens.py --force
```

Verification runs with `uv run pytest tests/unit/test_golden.py`.
