"""T-GLD-1: every committed golden trace reproduces exactly."""

from __future__ import annotations

import json

import pytest

from fleetforge.golden import GOLDEN_DIR, TRACE_SPECS, load_golden, run_trace

SPECS = {spec["name"]: spec for spec in TRACE_SPECS}


def test_all_goldens_are_committed() -> None:
    for name in SPECS:
        assert (GOLDEN_DIR / f"{name}.json").is_file(), f"missing golden {name}"


@pytest.mark.parametrize("name", sorted(SPECS))
def test_golden_reproduces(name: str) -> None:
    """T-GLD-1: digest, counters and sampled hashes match the committed trace."""
    golden = load_golden(name)
    fresh = run_trace(SPECS[name])
    assert fresh["chain_digest"] == golden["chain_digest"], name
    assert fresh["final_counters"] == golden["final_counters"], name
    assert fresh["samples"] == golden["samples"], name
    assert fresh["scenario_hash"] == golden["scenario_hash"], name


def test_golden_versions_present() -> None:
    for name in SPECS:
        payload = json.loads((GOLDEN_DIR / f"{name}.json").read_text("utf-8"))
        assert payload["simulator_version"]
        assert payload["catalogue_version"]
        assert payload["schema_version"] == 1
