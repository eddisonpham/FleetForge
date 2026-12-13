"""T-SCN-1/2/3: presets, invalid scenarios and the scenario hash."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from fleetforge.errors import ScenarioError
from fleetforge.scenario import list_presets, load_scenario
from fleetforge.scenario.models import Scenario
from fleetforge.scenario.presets import preset_paths

BASE: dict[str, Any] = {
    "schema_version": 1,
    "name": "test",
    "description": "test scenario",
    "tier": "nominal",
    "layout": "default_workflow",
}

EXPECTED_TIERS = {
    "nominal": "nominal",
    "single_conveyor": "single",
    "single_claw": "single",
    "single_amr": "single",
    "single_demand": "single",
    "single_sensor": "single",
    "compound_conveyor_claw": "compound",
    "compound_amr_demand": "compound",
    "shifted_severe": "shifted",
    "recovery_scripted": "recovery",
    "machine_faults": "compound",
}

EXPECTED_RATES = {
    "single_conveyor": {"belt_slowdown": 3000, "belt_jam": 3000},
    "single_claw": {"claw_grasp_failure": 3000, "claw_payload_drop": 3000},
    "single_amr": {"amr_unavailable": 5000},
    "single_demand": {"demand_surge": 5000},
    "single_sensor": {"sensor_dropout": 5000},
    "compound_conveyor_claw": {
        "belt_slowdown": 3000,
        "belt_jam": 2000,
        "claw_grasp_failure": 3000,
        "claw_payload_drop": 2000,
    },
    "compound_amr_demand": {"amr_unavailable": 4000, "demand_surge": 4000},
    "machine_faults": {"machine_breakdown": 2500},
    "shifted_severe": dict.fromkeys(
        EXPECTED_TIERS
        and (
            "belt_slowdown",
            "belt_jam",
            "claw_grasp_failure",
            "claw_payload_drop",
            "amr_unavailable",
            "demand_surge",
            "sensor_dropout",
        ),
        3000,
    ),
}

EXPECTED_MAX_CONCURRENT = {
    "single_conveyor": 1,
    "single_claw": 1,
    "single_amr": 1,
    "single_demand": 1,
    "single_sensor": 1,
    "compound_conveyor_claw": 2,
    "shifted_severe": 3,
}


def merged(**changes: Any) -> dict[str, Any]:
    data = dict(BASE)
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(data.get(key), dict):
            data[key] = {**data[key], **value}
        else:
            data[key] = value
    return data


def write_and_load(tmp_path: Path, data: dict[str, Any]) -> Scenario:
    path = tmp_path / "scenario.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return load_scenario(str(path))


def test_ten_presets_exist() -> None:
    names = set(preset_paths())
    assert names == set(EXPECTED_TIERS)
    listed = list_presets()
    assert len(listed) == 11
    assert all(row["tier"] and row["description"] for row in listed)


@pytest.mark.parametrize("name", sorted(EXPECTED_TIERS))
def test_preset_loads_and_matches_spec(name: str) -> None:
    """T-SCN-1: every preset validates with the tier, rates and level of docs/06."""
    scenario = load_scenario(name)
    assert scenario.tier == EXPECTED_TIERS[name]
    assert scenario.observation_level == 1
    assert scenario.horizon == 600
    assert scenario.arrival_permille == 90
    assert scenario.layout == "default_workflow"
    rates = {key: value for key, value in scenario.disruptions.rates_ppm.items() if value}
    assert rates == EXPECTED_RATES.get(name, {})
    if name in EXPECTED_MAX_CONCURRENT:
        assert scenario.disruptions.max_concurrent == EXPECTED_MAX_CONCURRENT[name]


def test_recovery_scripted_events() -> None:
    scenario = load_scenario("recovery_scripted")
    events = scenario.disruptions.scripted
    assert [(e.type, e.target, e.onset, e.duration) for e in events] == [
        ("belt_jam", "belt_b", 150, 25),
        ("claw_grasp_failure", "claw", 300, 60),
        ("amr_unavailable", "amr_1", 400, 40),
        ("sensor_dropout", "sensor", 450, 20),
    ]
    assert events[1].severity == 800
    assert events[3].agents == 7


def test_machine_faults_are_scripted_on_lines() -> None:
    scenario = load_scenario("machine_faults")
    events = scenario.disruptions.scripted
    assert [(event.type, event.target, event.onset) for event in events] == [
        ("machine_breakdown", "belt_a", 80),
        ("machine_breakdown", "belt_b", 220),
        ("belt_jam", "belt_b", 330),
    ]


def test_shifted_severe_bands() -> None:
    scenario = load_scenario("shifted_severe")
    band = scenario.disruptions.bands["claw_grasp_failure"]
    assert (band.severity_low, band.severity_high) == (600, 900)
    assert (band.duration_low, band.duration_high) == (50, 120)


INVALID_CASES: list[tuple[str, dict[str, Any], str]] = [
    ("empty name", {"name": ""}, "name"),
    ("horizon low", {"horizon": 99}, "horizon"),
    ("horizon high", {"horizon": 2001}, "horizon"),
    ("arrival high", {"arrival_permille": 1001}, "arrival_permille"),
    ("level three", {"observation_level": 3}, "observation_level"),
    ("bad tier", {"tier": "bogus"}, "tier"),
    ("negative seed", {"seeds": {"world": -1}}, "seeds.world"),
    ("seed too big", {"seeds": {"world": 2**63}}, "seeds.world"),
    ("bad layout", {"layout": "other"}, "layout"),
    ("unknown field", {"mystery": 1}, "mystery"),
    ("unknown rate", {"disruptions": {"rates_ppm": {"nope": 1}}}, "rates_ppm"),
    ("max concurrent", {"disruptions": {"max_concurrent": 4}}, "max_concurrent"),
    (
        "band order",
        {
            "disruptions": {
                "bands": {
                    "belt_slowdown": {
                        "severity_low": 700,
                        "severity_high": 300,
                        "duration_low": 10,
                        "duration_high": 20,
                    }
                }
            }
        },
        "severity_low",
    ),
    (
        "ineligible target",
        {
            "disruptions": {
                "scripted": [{"type": "belt_jam", "target": "claw", "onset": 10, "duration": 5}]
            }
        },
        "scripted",
    ),
    (
        "overlapping scripted",
        {
            "disruptions": {
                "scripted": [
                    {"type": "belt_jam", "target": "belt_a", "onset": 10, "duration": 5},
                    {"type": "belt_slowdown", "target": "belt_a", "onset": 12, "duration": 5},
                ]
            }
        },
        "scripted",
    ),
    (
        "onset beyond horizon",
        {
            "disruptions": {
                "scripted": [{"type": "belt_jam", "target": "belt_a", "onset": 700, "duration": 5}]
            }
        },
        "scripted",
    ),
    ("warmup too late", {"disruptions": {"warmup": 600}}, "warmup"),
    (
        "both amrs down",
        {
            "disruptions": {
                "scripted": [
                    {"type": "amr_unavailable", "target": "amr_0", "onset": 10, "duration": 5},
                    {"type": "amr_unavailable", "target": "amr_1", "onset": 12, "duration": 5},
                ]
            }
        },
        "scripted",
    ),
    (
        "sensor without agents",
        {
            "disruptions": {
                "scripted": [
                    {"type": "sensor_dropout", "target": "sensor", "onset": 10, "duration": 5}
                ]
            }
        },
        "scripted",
    ),
    (
        "severity out of range",
        {
            "disruptions": {
                "scripted": [
                    {
                        "type": "demand_surge",
                        "target": "demand",
                        "onset": 10,
                        "duration": 5,
                        "severity": 200,
                    }
                ]
            }
        },
        "scripted",
    ),
]


@pytest.mark.parametrize(
    ("label", "changes", "path"), INVALID_CASES, ids=[c[0] for c in INVALID_CASES]
)
def test_invalid_scenarios_rejected(
    tmp_path: Path, label: str, changes: dict[str, Any], path: str
) -> None:
    """T-SCN-2: invalid scenarios raise ScenarioError naming the failing field."""
    data = merged(**changes)
    with pytest.raises(ScenarioError) as excinfo:
        write_and_load(tmp_path, data)
    assert path in str(excinfo.value), str(excinfo.value)


def test_non_overridable_override_rejected() -> None:
    with pytest.raises(ScenarioError) as excinfo:
        load_scenario("nominal", {"name": "other"})
    assert "name" in str(excinfo.value)


def test_overrides_apply_and_resolve() -> None:
    scenario = load_scenario(
        "nominal",
        {"horizon": 120, "seeds": {"world": 42}, "arrival_permille": 10},
    )
    assert scenario.horizon == 120
    assert scenario.seeds.world == 42
    assert scenario.seeds.events == 1
    assert scenario.arrival_permille == 10


def test_hash_ignores_key_order_and_description(tmp_path: Path) -> None:
    """T-SCN-3: canonical hash is stable across key order and description."""
    a = load_scenario("nominal")
    reordered = {
        "layout": BASE["layout"],
        "tier": "nominal",
        "description": "a different description",
        "name": "nominal",
        "schema_version": 1,
        "disruptions": {"max_concurrent": 2},
    }
    path = tmp_path / "reordered.yaml"
    path.write_text(yaml.safe_dump(reordered), encoding="utf-8")
    b = load_scenario(str(path))
    assert a.hash() == b.hash()


def test_hash_changes_with_fields() -> None:
    base = load_scenario("nominal").hash()
    assert base != load_scenario("nominal", {"horizon": 601}).hash()
    assert base != load_scenario("nominal", {"seeds": {"world": 5}}).hash()
    assert base != load_scenario("single_amr").hash()


def test_hash_is_sha256_hex() -> None:
    digest = load_scenario("nominal").hash()
    assert len(digest) == 64
    assert set(digest) <= set("0123456789abcdef")


def test_unknown_preset_message() -> None:
    with pytest.raises(ScenarioError) as excinfo:
        load_scenario("does_not_exist")
    assert "unknown preset" in str(excinfo.value)
