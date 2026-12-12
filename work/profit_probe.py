"""Measure profit and shipments of the nine example runs (docs/10)."""

from __future__ import annotations

from fleetforge.server.examples import EXAMPLE_RUNS, measure


def main() -> None:
    """Print one row per example run: shipments, revenue, cost and profit."""
    print(f"{'example':16s} {'layout':18s} {'ship':>4s} {'revenue':>8s} {'cost':>7s} {'profit':>7s}")
    total = 0
    for entry in EXAMPLE_RUNS:
        row = measure(entry)
        total += row["profit"]
        print(
            f"{entry.id:16s} {entry.layout:18s} {row['shipped']:4d} {row['revenue']:8d} "
            f"{row['cost_total']:7d} {row['profit']:7d}"
        )
    print(f"{'total':16s} {'':18s} {'':4s} {'':8s} {'':7s} {total:7d}")


if __name__ == "__main__":
    main()
