"""T-ENV-0: the package imports and the version strings are semantic."""

from __future__ import annotations

import re

import fleetforge
from fleetforge.version import CATALOGUE_VERSION, SCHEMA_VERSION, SIMULATOR_VERSION

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def test_package_imports() -> None:
    assert fleetforge.__name__ == "fleetforge"


def test_versions_are_semantic() -> None:
    assert SEMVER.match(SIMULATOR_VERSION)
    assert SEMVER.match(CATALOGUE_VERSION)
    assert isinstance(SCHEMA_VERSION, int)
    assert SCHEMA_VERSION >= 1
