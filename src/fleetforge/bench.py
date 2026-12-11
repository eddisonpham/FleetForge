"""Throughput benchmark (docs/12 section 5)."""

from __future__ import annotations

import time
from typing import Any

from fleetforge.native.bridge import available as native_available
from fleetforge.runner import run_episode
from fleetforge.scenario.models import Scenario
from fleetforge.scenario.presets import load_scenario


def bench_once(
    scenario: Scenario, backend: str | None = None, record: bool = False
) -> dict[str, float]:
    """Run one timed episode and return tick counts and rates."""
    from fleetforge.recording import Recorder

    # A benchmark measures the tick loop, so skip the write-time shallow re-validation.
    recorder = Recorder(validate=False) if record else None
    start = time.perf_counter()
    result = run_episode(scenario, "fixed_roles", recorder=recorder, backend=backend)
    elapsed = time.perf_counter() - start
    ticks = max(result.ticks, 1)
    return {
        "ticks": float(result.ticks),
        "seconds": elapsed,
        "ticks_per_second": ticks / elapsed if elapsed > 0 else 0.0,
    }


def run_benchmark(
    ticks: int = 600, backend: str | None = None, record: bool = False
) -> list[dict[str, Any]]:
    """Benchmark the Python core and, when available, the native core."""
    rows: list[dict[str, Any]] = []
    scenario = load_scenario("nominal", {"horizon": max(ticks, 100)})
    rows.append({"backend": "py", "recording": record, **bench_once(scenario, "py", record)})
    if backend in (None, "native", "auto") and native_available():
        rows.append(
            {"backend": "native", "recording": record, **bench_once(scenario, "native", record)}
        )
    return rows


__all__ = ["bench_once", "run_benchmark"]
