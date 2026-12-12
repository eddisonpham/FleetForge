"""Measure every example run headless (dev tool)."""
from fleetforge.server.examples import EXAMPLE_RUNS, measure

total = 0
for entry in EXAMPLE_RUNS:
    row = measure(entry)
    total += row["profit"]
    print(f"{entry.id:16s} {entry.layout:14s} profit={row['profit']:6d} shipped={row['shipped']:3d}")
print("examples", len(EXAMPLE_RUNS), "total profit", total)
