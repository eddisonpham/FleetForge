"""Profile a simulated episode, with and without recording.

``fleetforge bench`` prints throughput; this tool shows where the time goes, which is what the
recording path needs: the Parquet writer, the frame payload or the tick itself.

Usage::

    uv run python scripts/profile_sim.py
    uv run python scripts/profile_sim.py --ticks 1200 --top 25
    uv run python scripts/profile_sim.py --recording --scenario recovery_scripted
"""

from __future__ import annotations

import argparse
import cProfile
import io
import os
import pstats
import tempfile
import time
from pathlib import Path

from fleetforge.bench import bench_once
from fleetforge.scenario.presets import load_scenario


def timed(
    scenario: str, ticks: int, recording: bool, runs_dir: Path | None = None
) -> dict[str, float]:
    """Time one clean run; profiling is measured separately because it perturbs speed."""
    loaded = load_scenario(scenario, {"horizon": ticks})
    previous = os.environ.get("FLEETFORGE_RUNS_DIR")
    if runs_dir is not None:
        os.environ["FLEETFORGE_RUNS_DIR"] = str(runs_dir)
    try:
        start = time.perf_counter()
        result = bench_once(loaded, "py", recording)
        elapsed = time.perf_counter() - start
    finally:
        if previous is None:
            os.environ.pop("FLEETFORGE_RUNS_DIR", None)
        else:
            os.environ["FLEETFORGE_RUNS_DIR"] = previous
    return {
        "ticks": result["ticks"],
        "seconds": elapsed,
        "ticks_per_second": result["ticks"] / elapsed if elapsed else 0.0,
    }


def profile_text(scenario: str, ticks: int, recording: bool, top: int) -> str:
    """Profile one episode and return the formatted report lines."""
    loaded = load_scenario(scenario, {"horizon": ticks})
    with tempfile.TemporaryDirectory() as temp:
        previous = os.environ.get("FLEETFORGE_RUNS_DIR")
        os.environ["FLEETFORGE_RUNS_DIR"] = temp
        profiler = cProfile.Profile()
        try:
            profiler.enable()
            bench_once(loaded, "py", recording)
            profiler.disable()
        finally:
            if previous is None:
                os.environ.pop("FLEETFORGE_RUNS_DIR", None)
            else:
                os.environ["FLEETFORGE_RUNS_DIR"] = previous
    stream = io.StringIO()
    stats = pstats.Stats(profiler, stream=stream)
    stats.sort_stats("cumulative")
    stats.print_stats(top)
    return stream.getvalue()


def main() -> int:
    """Run the timings and print a profile of the requested path."""
    parser = argparse.ArgumentParser(description="Profile a FleetForge episode")
    parser.add_argument("--scenario", default="nominal")
    parser.add_argument("--ticks", type=int, default=600)
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--recording", action="store_true", help="profile with the recorder on")
    args = parser.parse_args()

    timed(args.scenario, min(args.ticks, 100), False)  # warm imports and caches
    for label, recording, runs_dir in (
        ("headless ", False, None),
        ("recording", True, Path(tempfile.mkdtemp(prefix="fleetforge-profile-"))),
    ):
        best: dict[str, float] | None = None
        for _ in range(2 if not recording else 1):
            row = timed(args.scenario, args.ticks, recording, runs_dir)
            if best is None or row["ticks_per_second"] > best["ticks_per_second"]:
                best = row
        assert best is not None
        print(
            f"{label} {best['ticks']:.0f} ticks in {best['seconds']:.3f}s "
            f"= {best['ticks_per_second']:.0f} ticks/s"
        )

    print(f"\nTop {args.top} by cumulative time (recording={args.recording}):")
    print(profile_text(args.scenario, args.ticks, args.recording, args.top))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
