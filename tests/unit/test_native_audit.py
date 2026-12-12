"""T-NAT-18: the static audit of the native sources (docs/15 section 7)."""

from __future__ import annotations

from pathlib import Path

from fleetforge.native import audit


def test_the_native_tree_exists() -> None:
    files = audit.audited_files()
    names = {path.name for path in files}
    assert {"engine.hpp", "engine.cpp", "c_api.cpp", "fleetforge_c.h", "module.cpp"} <= names


def test_the_real_native_tree_is_clean() -> None:
    assert audit.audit(audit.audited_files()) == []


def test_the_audit_finds_every_forbidden_construct() -> None:
    text = (
        "float weight = 1;\n"
        "double length = 2;\n"
        "#include <random>\n"
        "std::unordered_map<int, int> lookup;\n"
        "std::unordered_set<int> seen;\n"
        "auto now = std::chrono::steady_clock::now();\n"
        "std::thread worker;\n"
    )
    found = audit.findings_in_text(text)
    assert len(found) == 7
    assert found[0].startswith("1: floating-point type")


def test_the_audit_accepts_integer_code() -> None:
    text = "#include <cstdint>\nstd::int64_t counter = 3;\nstd::array<std::int64_t, 4> fixed{};\n"
    assert audit.findings_in_text(text) == []


def test_a_planted_file_is_reported_with_its_line(tmp_path: Path) -> None:
    planted = tmp_path / "planted_check.cpp"
    planted.write_text("std::int64_t ok = 1;\nfloat bad = 0;\n", encoding="utf-8")
    problems = audit.audit([planted])
    assert len(problems) == 1
    assert problems[0].startswith("planted_check.cpp: 2:")
